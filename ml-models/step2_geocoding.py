"""
STEP 2: Geocoding Pipeline
  - Google Maps Geocoding API
  - Jakarta / Tangerang / Bekasi / Depok bias
  - Place details: name, opening hours
  - Persistent caching
  - Exponential-backoff retry
  - Strict coordinate validation
  - Tries ALL customer_search_names (primary + alternatives)
"""
import time
import googlemaps
import pandas as pd
from typing import Optional, Dict, Any, List
from config import CFG
from utils.logger import get_logger
from utils.cache import JSONCache

log = get_logger("Geocoding")

# Jakarta Bounding Box
JAKARTA_BBOX = {
    "lat_min": -6.85, "lat_max": -6.05,
    "lng_min": 106.45, "lng_max": 107.15,
}

# Bounds for Google Maps API (SW, NE corners)
JAKARTA_BOUNDS = {
    "southwest": {"lat": JAKARTA_BBOX["lat_min"], "lng": JAKARTA_BBOX["lng_min"]},
    "northeast": {"lat": JAKARTA_BBOX["lat_max"], "lng": JAKARTA_BBOX["lng_max"]},
}

def _is_in_jakarta_bbox(lat: float, lng: float) -> bool:
    """Check if coordinates fall within Jakarta area."""
    if lat is None or lng is None:
        return False
    return (
        JAKARTA_BBOX["lat_min"] <= lat <= JAKARTA_BBOX["lat_max"]
        and JAKARTA_BBOX["lng_min"] <= lng <= JAKARTA_BBOX["lng_max"]
    )

class Geocoder:
    """Production geocoder with cache, retry, and place-details fetch."""
    def __init__(self):
        self.client = googlemaps.Client(key=CFG.GOOGLE_API_KEY)
        self.cache = JSONCache(CFG.GEOCODE_CACHE_FILE)
        self._api_calls = 0
        log.info("Geocoder initialised (cache size: %d)", self.cache.size())

    # Internal retry wrapper with exponential backoff
    def _retry(self, func, *args, **kwargs) -> Any:
        for attempt in range(1, CFG.GEOCODE_MAX_RETRIES + 1):
            try:
                result = func(*args, **kwargs)
                self._api_calls += 1

                return result
            except googlemaps.exceptions.ApiError as e:
                log.warning(f"API error (attempt {attempt}): {e}")
            except googlemaps.exceptions.TransportError as e:
                log.warning(f"Network error (attempt {attempt}): {e}")
            except Exception as e:
                log.warning(f"Unexpected error (attempt {attempt}): {e}")

            delay = CFG.GEOCODE_RETRY_DELAY * (2 ** (attempt - 1))
            log.info(f"Retrying in {delay:.1f}s ...")
            time.sleep(delay)

        log.error("All retries failed.")

        return None

    # Try multiple geocoding strategies for a single customer name
    def _try_geocode_strategies_single(
        self,
        address: str,
        customer_name: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Try multiple query strategies for ONE customer name.
        Return the first result that falls within Jakarta bbox.
        """
        strategies = [
            # Strategy 1: Full name + address (most specific)
            (
                f"{customer_name}, {address}",
                {
                    "region": CFG.GEOCODE_COUNTRY,
                    "language": "id",
                    "bounds": JAKARTA_BOUNDS,
                },
            ),
            # Strategy 2: Address only with bounds
            (
                f"{address}, Jakarta, Indonesia",
                {
                    "region": CFG.GEOCODE_COUNTRY,
                    "language": "id",
                    "bounds": JAKARTA_BOUNDS,
                },
            ),
            # Strategy 3: Name + "Jakarta"
            (
                f"{customer_name}, Jakarta, Indonesia",
                {
                    "region": CFG.GEOCODE_COUNTRY,
                    "language": "id",
                    "bounds": JAKARTA_BOUNDS,
                },
            ),
            # Strategy 4: Address with component filter
            (
                address,
                {
                    "components": {"country": "ID"},
                    "language": "id",
                    "bounds": JAKARTA_BOUNDS,
                },
            ),
        ]

        for idx, (query, kwargs) in enumerate(strategies):
            if not query.strip() or query.strip() == ", Jakarta, Indonesia":
                continue

            log.debug(f"  Strategy {idx + 1}: '{query}'")
            result = self._retry(self.client.geocode, query, **kwargs)

            if not result:
                continue

            # Check all candidates, not just the first result
            for candidate in result:
                loc = candidate["geometry"]["location"]
                lat = loc["lat"]
                lng = loc["lng"]

                if _is_in_jakarta_bbox(lat, lng):
                    log.debug(f"  ✅ Strategy {idx + 1} hit: ({lat}, {lng})")

                    return {
                        "lat": lat,
                        "lng": lng,
                        "formatted_address": candidate.get(
                            "formatted_address", ""
                        ),
                        "place_id": candidate.get("place_id", ""),
                        "strategy": idx + 1,
                    }
                else:
                    log.debug(
                        f"  ⚠️ Strategy {idx + 1} outside bbox: ({lat}, {lng}) "
                        f"- {candidate.get('formatted_address', '')}"
                    )

        return None

    # Try geocoding across all search names (primary + alternatives)
    def _try_geocode_strategies(
        self,
        address: str,
        search_names: List[str],
    ) -> Optional[Dict[str, Any]]:
        """
        Iterate over customer_search_names (primary first, then alts).
        Return the first result that falls within Jakarta bbox.
        """
        for name_idx, name in enumerate(search_names):
            label = "primary" if name_idx == 0 else f"alt-{name_idx}"
            log.debug(f"  Trying name ({label}): '{name}'")

            geo = self._try_geocode_strategies_single(address, name)
            if geo:
                geo["matched_name"] = name
                geo["matched_name_type"] = label
                
                return geo

        return None

    # Find nearby place using Places API, tries all search names
    def _find_nearby_place(
        self,
        address: str,
        search_names: List[str],
    ) -> Optional[Dict[str, Any]]:
        """
        Use Places Text Search as last resort.
        Tries each name in search_names until a Jakarta-bbox result is found.
        """
        for name_idx, name in enumerate(search_names):
            label = "primary" if name_idx == 0 else f"alt-{name_idx}"
            query = f"{name} {address} Jakarta"

            log.debug(f"  Places API ({label}): '{query}'")

            try:
                result = self._retry(
                    self.client.places,
                    query=query,
                    location=f"{CFG.DEPOT_LAT},{CFG.DEPOT_LNG}",
                    radius=50000,   # 50km radius from depot
                    language="id",
                )
            except Exception as e:
                log.warning(f"Places search failed for '{name}': {e}")

                continue

            if not result or "results" not in result or not result["results"]:
                continue

            for place in result["results"]:
                loc = place["geometry"]["location"]
                lat = loc["lat"]
                lng = loc["lng"]

                if _is_in_jakarta_bbox(lat, lng):
                    return {
                        "lat": lat,
                        "lng": lng,
                        "formatted_address": place.get("formatted_address", ""),
                        "place_id": place.get("place_id", ""),
                        "place_name": place.get("name", ""),
                        "strategy": "places_api",
                        "matched_name": name,
                        "matched_name_type": label,
                    }

        return None

    # Geocode a single address using the full search_names list
    def geocode_address(
        self,
        address: str,
        customer_name: str = "",
        search_names: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Returns dict with: lat, lng, formatted_address, place_name,
        opening_hours, place_id, matched_name, matched_name_type.

        `search_names` comes from customer_search_names (primary + alts).
        Falls back to [customer_name] if not provided.
        """
        # Build search names list, fall back to customer_name if empty
        if not search_names:
            search_names = [customer_name] if customer_name else []

        # Deduplicate while preserving insertion order
        seen = set()
        unique_names = []

        for n in search_names:
            if n and n not in seen:
                seen.add(n)
                unique_names.append(n)

        search_names = unique_names

        # Cache lookup keyed on primary name + address
        cache_key = f"{customer_name}|||{address}"
        cached = self.cache.get(cache_key)

        if cached:
            if _is_in_jakarta_bbox(cached.get("lat"), cached.get("lng")):
                return cached
            else:
                log.warning(
                    f"Cached result outside bbox, re-geocoding: "
                    f"{customer_name}"
                )
                self.cache.delete(cache_key)

        # Try all geocoding strategies across all search names
        geo = self._try_geocode_strategies(address, search_names)

        # Fallback: Places API text search across all names
        if not geo:
            log.info(
                f"  Trying Places API for: {customer_name}"
                + (
                    f" (+ {len(search_names) - 1} alt names)"
                    if len(search_names) > 1
                    else ""
                )
            )
            geo = self._find_nearby_place(address, search_names)

        if not geo:
            log.warning(f"❌ Geocode FAILED: {customer_name} | {address}")
            return None

        entry = {
            "lat": geo["lat"],
            "lng": geo["lng"],
            "formatted_address": geo.get("formatted_address", ""),
            "place_id": geo.get("place_id", ""),
            "place_name": geo.get("place_name"),
            "opening_hours": None,
            "geocode_strategy": geo.get("strategy"),
            "matched_name": geo.get("matched_name"),
            "matched_name_type": geo.get("matched_name_type"),
        }

        # Fetch Place Details for name and opening hours
        place_id = entry["place_id"]
        if place_id:
            details = self._fetch_place_details(place_id)

            if details:
                if not entry["place_name"]:
                    entry["place_name"] = details.get("name")

                hours = details.get("opening_hours", {})
                entry["opening_hours"] = hours.get("weekday_text", None)

        # Final bbox validation before writing to cache
        if _is_in_jakarta_bbox(entry["lat"], entry["lng"]):
            self.cache.set(cache_key, entry)
            matched_info = ""

            if entry.get("matched_name_type") and entry["matched_name_type"] != "primary":
                matched_info = (
                    f" (matched via {entry['matched_name_type']}: "
                    f"'{entry.get('matched_name', '')}')"
                )
            log.info(
                f"  ✅ {customer_name}: "
                f"({entry['lat']:.6f}, {entry['lng']:.6f}) "
                f"[strategy {entry.get('geocode_strategy')}]"
                f"{matched_info}"
            )

            return entry
        else:
            log.warning(
                f"  ⚠️ Result outside Jakarta bbox: {customer_name} "
                f"({entry['lat']}, {entry['lng']})"
            )

            return None

    def _fetch_place_details(self, place_id: str) -> Optional[dict]:
        """Fetch name + opening hours from Place Details API."""
        result = self._retry(
            self.client.place,
            place_id,
            fields=["name", "opening_hours"],
            language="id",
        )

        if result and "result" in result:
            return result["result"]
        
        return None

    # Batch geocode an entire DataFrame
    def geocode_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Adds columns: lat, lng, formatted_address, place_name,
        opening_hours, geocode_status, geocode_strategy,
        matched_name, matched_name_type
        """
        log.info(f"STEP 2: GEOCODING  ({len(df)} rows)")

        results = []

        from tqdm import tqdm

        for _, row in tqdm(df.iterrows(), total=len(df), desc="Geocoding"):
            address = row.get("address_cleaned", row.get("address", ""))
            name = row.get("customer_cleaned", "")

            # Pull search_names from Step 1 output if available
            search_names = row.get("customer_search_names", None)
            
            if search_names is None or (
                isinstance(search_names, float) and pd.isna(search_names)
            ):
                # Fall back to building list from cleaned name + alt name
                search_names = [name] if name else []
                alt = row.get("customer_alt_name")

                if alt and isinstance(alt, str):
                    for part in alt.split(" / "):
                        part = part.strip()

                        if part:
                            search_names.append(part)

            geo = self.geocode_address(
                address,
                customer_name=name,
                search_names=search_names,
            )

            row_dict = row.to_dict()

            if geo:
                row_dict.update(
                    {
                        "lat": geo["lat"],
                        "lng": geo["lng"],
                        "formatted_address": geo["formatted_address"],
                        "place_name": geo.get("place_name"),
                        "opening_hours": geo.get("opening_hours"),
                        "geocode_status": "OK",
                        "geocode_strategy": geo.get("geocode_strategy"),
                        "matched_name": geo.get("matched_name"),
                        "matched_name_type": geo.get("matched_name_type"),
                    }
                )
            else:
                row_dict.update(
                    {
                        "lat": None,
                        "lng": None,
                        "formatted_address": None,
                        "place_name": None,
                        "opening_hours": None,
                        "geocode_status": "FAILED",
                        "geocode_strategy": None,
                        "matched_name": None,
                        "matched_name_type": None,
                    }
                )

            results.append(row_dict)

        df_geo = pd.DataFrame(results)

        ok = (df_geo["geocode_status"] == "OK").sum()
        fail = (df_geo["geocode_status"] == "FAILED").sum()
        log.info(
            f"Geocoding done: {ok} OK, {fail} FAILED, "
            f"{self._api_calls} API calls"
        )

        # Log alternative name match statistics
        if ok > 0:
            valid = df_geo[df_geo["geocode_status"] == "OK"]
            alt_matches = valid[
                valid["matched_name_type"].notna()
                & (valid["matched_name_type"] != "primary")
            ]

            if len(alt_matches) > 0:
                log.info(
                    f"  {len(alt_matches)} resolved via alternative names"
                )

            log.info(
                f"Coordinate ranges: "
                f"lat [{valid['lat'].min():.4f}, {valid['lat'].max():.4f}], "
                f"lng [{valid['lng'].min():.4f}, {valid['lng'].max():.4f}]"
            )

        return df_geo

    # Validate that all coordinates fall within the Jakarta bbox
    @staticmethod
    def validate_coordinates(df: pd.DataFrame) -> pd.DataFrame:
        """Flag rows outside a reasonable bounding box."""
        mask = df["lat"].between(
            JAKARTA_BBOX["lat_min"], JAKARTA_BBOX["lat_max"]
        ) & df["lng"].between(
            JAKARTA_BBOX["lng_min"], JAKARTA_BBOX["lng_max"]
        )
        outside = (~mask & df["lat"].notna()).sum()

        if outside > 0:
            log.warning(f"⚠️ {outside} locations outside Jakarta bbox")
            bad = df[~mask & df["lat"].notna()]

            for _, row in bad.iterrows():
                log.warning(
                    f"  Outside bbox: "
                    f"{row.get('customer_cleaned', 'N/A')} "
                    f"({row['lat']}, {row['lng']})"
                )

        df["coord_valid"] = mask
        
        return df