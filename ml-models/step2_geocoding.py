"""
STEP 2: Geocoding Pipeline
  - Google Maps Geocoding API
  - Jakarta / Tangerang / Bekasi / Depok bias
  - Place details: name, opening hours
  - Persistent caching
  - Exponential-backoff retry
  - Strict coordinate validation
"""
import time
import googlemaps
import pandas as pd
from typing import Optional, Dict, Any, Tuple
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
        JAKARTA_BBOX["lat_min"] <= lat <= JAKARTA_BBOX["lat_max"] and
        JAKARTA_BBOX["lng_min"] <= lng <= JAKARTA_BBOX["lng_max"]
    )

class Geocoder:
    """Production geocoder with cache, retry, and place-details fetch."""
    def __init__(self):
        self.client = googlemaps.Client(key=CFG.GOOGLE_API_KEY)
        self.cache = JSONCache(CFG.GEOCODE_CACHE_FILE)
        self._api_calls = 0
        log.info("Geocoder initialised (cache size: %d)", self.cache.size())

    # internal: retry wrapper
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

    # Try multiple geocoding strategies
    def _try_geocode_strategies(
        self,
        address: str,
        customer_name: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Try multiple query strategies, from most specific to least.
        Return the first result that falls within Jakarta bbox.
        """
        # List of (query, kwargs) strategies ordered by specificity
        strategies = [
            # Strategy 1: Full name + address + area (most specific)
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
            # Strategy 3: Name + "Jakarta" (for well-known places)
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

            # Check ALL results, not just the first one
            for candidate in result:
                loc = candidate["geometry"]["location"]
                lat = loc["lat"]
                lng = loc["lng"]

                if _is_in_jakarta_bbox(lat, lng):
                    log.debug(f"  ✅ Strategy {idx + 1} hit: ({lat}, {lng})")

                    return {
                        "lat": lat,
                        "lng": lng,
                        "formatted_address": candidate.get("formatted_address", ""),
                        "place_id": candidate.get("place_id", ""),
                        "strategy": idx + 1,
                    }
                else:
                    log.debug(
                        f"  ⚠️ Strategy {idx + 1} outside bbox: ({lat}, {lng}) "
                        f"- {candidate.get('formatted_address', '')}"
                    )

        return None

    # Find nearby place using Places API
    def _find_nearby_place(
        self,
        address: str,
        customer_name: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Use Places Text Search as last resort — more accurate for businesses.
        """
        query = f"{customer_name} {address} Jakarta"
        
        try:
            result = self._retry(
                self.client.places,
                query=query,
                location=f"{CFG.DEPOT_LAT},{CFG.DEPOT_LNG}",
                radius=50000,  # 50km radius from depot
                language="id",
            )
        except Exception as e:
            log.warning(f"Places search failed: {e}")

            return None

        if not result or "results" not in result or not result["results"]:
            return None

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
                }

        return None

    # geocode a single address
    def geocode_address(
        self,
        address: str,
        customer_name: str = "",
    ) -> Optional[Dict[str, Any]]:
        """
        Returns dict with: lat, lng, formatted_address, place_name,
        opening_hours, place_id
        """
        cache_key = f"{customer_name}|||{address}"
        cached = self.cache.get(cache_key)

        # Validate cached result is in bbox
        if cached:
            if _is_in_jakarta_bbox(cached.get("lat"), cached.get("lng")):
                return cached
            else:
                log.warning(
                    f"Cached result outside bbox, re-geocoding: {customer_name}"
                )
                self.cache.delete(cache_key)

        # Try geocoding strategies
        geo = self._try_geocode_strategies(address, customer_name)

        # Fallback: Places API text search
        if not geo:
            log.info(f"  Trying Places API for: {customer_name}")
            geo = self._find_nearby_place(address, customer_name)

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
        }

        # Fetch Place Details (name + hours)
        place_id = entry["place_id"]
        if place_id:
            details = self._fetch_place_details(place_id)

            if details:
                if not entry["place_name"]:
                    entry["place_name"] = details.get("name")

                hours = details.get("opening_hours", {})
                entry["opening_hours"] = hours.get("weekday_text", None)

        # Final validation before caching
        if _is_in_jakarta_bbox(entry["lat"], entry["lng"]):
            self.cache.set(cache_key, entry)
            log.info(
                f"  ✅ {customer_name}: ({entry['lat']:.6f}, {entry['lng']:.6f}) "
                f"[strategy {entry.get('geocode_strategy')}]"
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

    # batch geocode a dataframe
    def geocode_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Adds columns: lat, lng, formatted_address, place_name,
        opening_hours, geocode_status
        """
        log.info(f"STEP 2: GEOCODING  ({len(df)} rows)")

        results = []

        from tqdm import tqdm

        for _, row in tqdm(df.iterrows(), total=len(df), desc="Geocoding"):
            address = row.get("address_cleaned", row.get("address", ""))
            name = row.get("customer_cleaned", "")
            geo = self.geocode_address(address, customer_name=name)

            row_dict = row.to_dict()

            if geo:
                row_dict.update({
                    "lat": geo["lat"],
                    "lng": geo["lng"],
                    "formatted_address": geo["formatted_address"],
                    "place_name": geo.get("place_name"),
                    "opening_hours": geo.get("opening_hours"),
                    "geocode_status": "OK",
                    "geocode_strategy": geo.get("geocode_strategy"),
                })
            else:
                row_dict.update({
                    "lat": None, "lng": None,
                    "formatted_address": None,
                    "place_name": None,
                    "opening_hours": None,
                    "geocode_status": "FAILED",
                    "geocode_strategy": None,
                })

            results.append(row_dict)

        df_geo = pd.DataFrame(results)

        ok = (df_geo["geocode_status"] == "OK").sum()
        fail = (df_geo["geocode_status"] == "FAILED").sum()
        log.info(f"Geocoding done: {ok} OK, {fail} FAILED, {self._api_calls} API calls")

        # Summary of coordinates
        if ok > 0:
            valid = df_geo[df_geo["geocode_status"] == "OK"]
            log.info(
                f"Coordinate ranges: "
                f"lat [{valid['lat'].min():.4f}, {valid['lat'].max():.4f}], "
                f"lng [{valid['lng'].min():.4f}, {valid['lng'].max():.4f}]"
            )

        return df_geo

    # validate coordinates are in greater-Jakarta bbox
    @staticmethod
    def validate_coordinates(df: pd.DataFrame) -> pd.DataFrame:
        """Flag rows outside a reasonable bounding box."""
        mask = (
            df["lat"].between(JAKARTA_BBOX["lat_min"], JAKARTA_BBOX["lat_max"]) &
            df["lng"].between(JAKARTA_BBOX["lng_min"], JAKARTA_BBOX["lng_max"])
        )
        outside = (~mask & df["lat"].notna()).sum()

        if outside > 0:
            log.warning(f"⚠️ {outside} locations outside Jakarta")
            
            # Log which ones are outside
            bad = df[~mask & df["lat"].notna()]
            for _, row in bad.iterrows():
                log.warning(
                    f"  Outside bbox: {row.get('customer_cleaned', 'N/A')} "
                    f"({row['lat']}, {row['lng']})"
                )

        df["coord_valid"] = mask
        
        return df