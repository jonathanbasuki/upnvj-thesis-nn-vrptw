"""
STEP 2B: Export Geocoded Data to New File
  - CSV   → easy to open in Excel / Google Sheets
  - JSON  → for programming / API purposes
  - XLSX  → Excel format (optional)

Output columns:
  - customer_initial
  - cluster  
  - customer (original)
  - customer_cleaned
  - address (original)
  - address_cleaned
  - lat
  - lng
  - formatted_address (from Google)
  - place_name (from Google)
  - opening_hours_raw (from Google, list)
  - open_time (parsed, HH:MM)
  - close_time (parsed, HH:MM)
  - geocode_status
  - coord_valid
"""

import os
import json
import pandas as pd
from datetime import datetime
from typing import Optional, Tuple, List

from config import CFG
from utils.logger import get_logger

log = get_logger("ExportGeo")


# PARSE OPENING HOURS → open_time, close_time
def _parse_hours_to_hhmm(
    opening_hours_raw,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Parse Google's weekday_text list to HH:MM format.

    Input example:
      ["Monday: 08:00 – 21:00", "Tuesday: 08:00 – 21:00", ...]

    Output:
      ("08:00", "21:00")

    Logic:
      - Look for today's entry first
      - If not found, take the first valid entry
      - If all fail, return (None, None)
    """
    if not opening_hours_raw:
        return (None, None)

    if isinstance(opening_hours_raw, str):
        try:
            opening_hours_raw = json.loads(opening_hours_raw)
        except (json.JSONDecodeError, TypeError):
            return (None, None)

    if not isinstance(opening_hours_raw, list):
        return (None, None)

    # Get today's name in English
    today_name = datetime.now().strftime("%A").lower()

    # Priority order: today's entry first, then the first valid entry
    entries_to_try = []

    for entry in opening_hours_raw:
        if not isinstance(entry, str):
            continue
        if today_name in entry.lower():
            entries_to_try.insert(0, entry)  # highest priority
        else:
            entries_to_try.append(entry)

    for entry in entries_to_try:
        try:
            # Supported formats:
            # "Monday: 08:00 – 21:00"
            # "Monday: 8:00 AM – 9:00 PM"
            # "Senin: 08.00 – 21.00"

            # Take the part after ":"
            if ":" in entry:
                parts = entry.split(":", 1)
                if len(parts) < 2:
                    continue
                time_part = parts[1].strip()
            else:
                time_part = entry.strip()

            # Skip if closed
            if any(word in time_part.lower() for word in
                   ["closed", "tutup", "libur"]):
                continue

            # Handle open 24 hours
            if any(word in time_part.lower() for word in
                   ["24 hours", "24 jam", "open 24"]):
                return ("00:00", "23:59")

            # Detect time range separator: "–", "-", "to", "sampai"
            separator = None
            for sep in ["–", "—", "-", " to ", " sampai "]:
                if sep in time_part:
                    separator = sep
                    break

            if not separator:
                continue

            open_str, close_str = time_part.split(separator, 1)
            open_str = open_str.strip()
            close_str = close_str.strip()

            # Normalize to HH:MM format
            open_hhmm = _normalize_time(open_str)
            close_hhmm = _normalize_time(close_str)

            if open_hhmm and close_hhmm:
                return (open_hhmm, close_hhmm)

        except (ValueError, IndexError):
            continue

    return (None, None)


def _normalize_time(time_str: str) -> Optional[str]:
    """
    Normalize various time formats to HH:MM.

    Example input → output:
      "08:00"       → "08:00"
      "8:00"        → "08:00"
      "08.00"       → "08:00"
      "8:00 AM"     → "08:00"
      "9:00 PM"     → "21:00"
      "21:00"       → "21:00"
    """
    if not time_str:
        return None

    time_str = time_str.strip().upper()

    # Detect AM/PM
    is_pm = "PM" in time_str
    is_am = "AM" in time_str
    time_str = time_str.replace("AM", "").replace("PM", "").strip()

    # Replace "." with ":"
    time_str = time_str.replace(".", ":")

    # Parse hour and minute
    parts = time_str.split(":")
    if len(parts) < 2:
        # Handle input like "8" with no minutes
        try:
            hour = int(parts[0])
            minute = 0
        except ValueError:
            return None
    else:
        try:
            hour = int(parts[0])
            minute = int(parts[1][:2])  # take first 2 digits only
        except ValueError:
            return None

    # Convert AM/PM to 24-hour format
    if is_pm and hour < 12:
        hour += 12
    if is_am and hour == 12:
        hour = 0

    if 0 <= hour <= 23 and 0 <= minute <= 59:
        return f"{hour:02d}:{minute:02d}"

    return None


# PROCESS DATAFRAME → ADD PARSED COLUMNS
def enrich_with_parsed_hours(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add open_time and close_time (HH:MM) columns
    parsed from opening_hours_raw.

    Falls back to default values from config if not available.
    """
    df = df.copy()

    open_times = []
    close_times = []
    hour_sources = []

    for _, row in df.iterrows():
        raw_hours = row.get("opening_hours")

        open_t, close_t = _parse_hours_to_hhmm(raw_hours)

        if open_t and close_t:
            open_times.append(open_t)
            close_times.append(close_t)
            hour_sources.append("GOOGLE_PLACES")
        else:
            # Fall back to default hours from config
            open_times.append(CFG.DEFAULT_OPEN)
            close_times.append(CFG.DEFAULT_CLOSE)
            hour_sources.append("DEFAULT")

    df["open_time"] = open_times
    df["close_time"] = close_times
    df["hours_source"] = hour_sources

    # Log statistics
    from_google = sum(1 for s in hour_sources if s == "GOOGLE_PLACES")
    from_default = sum(1 for s in hour_sources if s == "DEFAULT")
    log.info(
        f"Opening hours: {from_google} from Google, "
        f"{from_default} using default ({CFG.DEFAULT_OPEN}-{CFG.DEFAULT_CLOSE})"
    )

    return df


# EXPORT FUNCTIONS

# Column order for export
EXPORT_COLUMNS = [
    "customer_initial",
    "cluster",
    "customer",            # original
    "customer_cleaned",
    "address",             # original
    "address_cleaned",
    "lat",
    "lng",
    "formatted_address",
    "place_name",
    "open_time",
    "close_time",
    "hours_source",
    "opening_hours",       # raw from Google (for reference)
    "geocode_status",
    "coord_valid",
]


def _prepare_export_df(df: pd.DataFrame) -> pd.DataFrame:
    """Prepare DataFrame with clean columns ready for export."""

    # Add open_time / close_time columns
    df = enrich_with_parsed_hours(df)

    # Select only available columns
    available_cols = [c for c in EXPORT_COLUMNS if c in df.columns]
    export_df = df[available_cols].copy()

    # Convert opening_hours list to string for readability in CSV
    if "opening_hours" in export_df.columns:
        export_df["opening_hours"] = export_df["opening_hours"].apply(
            lambda x: " | ".join(x) if isinstance(x, list) else str(x) if x else ""
        )

    # Sort by cluster then customer_initial
    sort_cols = [c for c in ["cluster", "customer_initial"] if c in export_df.columns]
    if sort_cols:
        export_df = export_df.sort_values(sort_cols).reset_index(drop=True)

    return export_df


def export_to_csv(
    df: pd.DataFrame,
    filepath: str = "data/geocoded_customers.csv",
) -> str:
    """
    Export geocoding results to CSV.
    Can be opened directly in Excel / Google Sheets.
    """
    log.info("EXPORT GEOCODED DATA → CSV")

    export_df = _prepare_export_df(df)

    os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
    export_df.to_csv(filepath, index=False, encoding="utf-8-sig")
    #                                        utf-8-sig ensures Excel can read Indonesian characters

    log.info(f"✓ CSV exported: {filepath}")
    log.info(f"  Rows: {len(export_df)}")
    log.info(f"  Columns: {list(export_df.columns)}")

    _print_summary(export_df)
    return filepath


def export_to_json(
    df: pd.DataFrame,
    filepath: str = "data/geocoded_customers.json",
) -> str:
    """Export geocoding results to structured JSON."""
    log.info("EXPORT GEOCODED DATA → JSON")

    export_df = _prepare_export_df(df)

    output = {
        "metadata": {
            "exported_at": datetime.now().isoformat(),
            "total_customers": len(export_df),
            "depot": {
                "lat": CFG.DEPOT_LAT,
                "lng": CFG.DEPOT_LNG,
                "address": CFG.DEPOT_ADDRESS,
            },
            "defaults": {
                "open_time": CFG.DEFAULT_OPEN,
                "close_time": CFG.DEFAULT_CLOSE,
            },
            "coverage": {
                "has_coordinates": int((export_df.get("geocode_status") == "OK").sum())
                    if "geocode_status" in export_df.columns else len(export_df),
                "has_google_hours": int((export_df.get("hours_source") == "GOOGLE_PLACES").sum())
                    if "hours_source" in export_df.columns else 0,
                "using_default_hours": int((export_df.get("hours_source") == "DEFAULT").sum())
                    if "hours_source" in export_df.columns else 0,
            },
        },
        "customers": export_df.to_dict("records"),
    }

    os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2, default=str)

    log.info(f"✓ JSON exported: {filepath}")
    log.info(f"  Rows: {len(export_df)}")

    _print_summary(export_df)
    return filepath


def export_to_excel(
    df: pd.DataFrame,
    filepath: str = "data/geocoded_customers.xlsx",
) -> str:
    """
    Export to Excel with formatting.
    Requires: pip install openpyxl
    """
    log.info("EXPORT GEOCODED DATA → EXCEL")

    try:
        import openpyxl
    except ImportError:
        log.warning("openpyxl not installed. Run: pip install openpyxl")
        log.warning("Falling back to CSV export...")
        return export_to_csv(df, filepath.replace(".xlsx", ".csv"))

    export_df = _prepare_export_df(df)

    os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)

    with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
        # Sheet 1: Main data
        export_df.to_excel(writer, sheet_name="Geocoded Data", index=False)

        # Sheet 2: Summary statistics
        summary_data = {
            "Metric": [
                "Total Customers",
                "Geocode OK",
                "Geocode Failed",
                "Hours from Google",
                "Hours Default",
                "Default Open",
                "Default Close",
                "Export Date",
            ],
            "Value": [
                len(export_df),
                int((export_df.get("geocode_status", pd.Series()) == "OK").sum()),
                int((export_df.get("geocode_status", pd.Series()) == "FAILED").sum()),
                int((export_df.get("hours_source", pd.Series()) == "GOOGLE_PLACES").sum()),
                int((export_df.get("hours_source", pd.Series()) == "DEFAULT").sum()),
                CFG.DEFAULT_OPEN,
                CFG.DEFAULT_CLOSE,
                datetime.now().strftime("%Y-%m-%d %H:%M"),
            ],
        }
        pd.DataFrame(summary_data).to_excel(
            writer, sheet_name="Summary", index=False
        )

        # Sheet 3: Customers with missing opening hours (for follow-up)
        if "hours_source" in export_df.columns:
            no_hours = export_df[export_df["hours_source"] == "DEFAULT"]
            if len(no_hours) > 0:
                no_hours.to_excel(
                    writer, sheet_name="Missing Hours", index=False
                )

        # Auto-fit column width for all sheets
        for sheet_name in writer.sheets:
            ws = writer.sheets[sheet_name]
            for col in ws.columns:
                max_length = 0
                column_letter = col[0].column_letter
                for cell in col:
                    try:
                        if cell.value:
                            max_length = max(max_length, len(str(cell.value)))
                    except (TypeError, AttributeError):
                        pass
                adjusted_width = min(max_length + 2, 50)
                ws.column_dimensions[column_letter].width = adjusted_width

    log.info(f"✓ Excel exported: {filepath}")
    log.info(f"  Rows: {len(export_df)}")
    log.info(f"  Sheets: Geocoded Data, Summary, Missing Hours")

    _print_summary(export_df)
    return filepath


# SUMMARY PRINTER
def _print_summary(df: pd.DataFrame):
    """Print a summary of the exported data."""
    total = len(df)

    geo_ok = int((df.get("geocode_status", pd.Series()) == "OK").sum()) \
        if "geocode_status" in df.columns else "N/A"
    geo_fail = int((df.get("geocode_status", pd.Series()) == "FAILED").sum()) \
        if "geocode_status" in df.columns else "N/A"

    from_google = int((df.get("hours_source", pd.Series()) == "GOOGLE_PLACES").sum()) \
        if "hours_source" in df.columns else "N/A"
    from_default = int((df.get("hours_source", pd.Series()) == "DEFAULT").sum()) \
        if "hours_source" in df.columns else "N/A"

    log.info("┌────────────────────────────────────────────────┐")
    log.info("│          GEOCODED EXPORT SUMMARY               │")
    log.info("├────────────────────────────────────────────────┤")
    log.info(f"│ Total customers:        {total:>6}                 │")
    log.info(f"│ Geocode OK:             {geo_ok:>6}                 │")
    log.info(f"│ Geocode FAILED:         {geo_fail:>6}                 │")
    log.info(f"│ Hours from Google:      {from_google:>6}                 │")
    log.info(f"│ Hours DEFAULT:          {from_default:>6}                 │")
    log.info(f"│ Default: {CFG.DEFAULT_OPEN} - {CFG.DEFAULT_CLOSE}                        │")
    log.info("└────────────────────────────────────────────────┘")

    # Print sample rows
    if total > 0:
        log.info("\n  📋 Sample data (first 3 rows):")
        sample_cols = ["customer_cleaned", "lat", "lng", "open_time", "close_time", "hours_source"]
        available = [c for c in sample_cols if c in df.columns]
        for _, row in df.head(3).iterrows():
            parts = [f"{c}={row[c]}" for c in available]
            log.info(f"    {' | '.join(parts)}")


# MAIN EXPORT FUNCTION (called from main.py)
def export_geocoded_data(
    df: pd.DataFrame,
    formats: List[str] = None,
    output_dir: str = "data",
) -> dict:
    """
    Export geocoding results to multiple formats.

    Args:
        df: geocoded DataFrame
        formats: list of "csv", "json", "xlsx" (default: all)
        output_dir: output folder

    Returns:
        dict of {format: filepath}
    """
    if formats is None:
        formats = ["csv", "json", "xlsx"]

    results = {}
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    for fmt in formats:
        if fmt == "csv":
            path = os.path.join(output_dir, f"geocoded_customers_{timestamp}.csv")
            results["csv"] = export_to_csv(df, path)

            # Also save a timestampless version (overwrite) for convenience
            latest_path = os.path.join(output_dir, "geocoded_customers_latest.csv")
            export_to_csv(df, latest_path)

        elif fmt == "json":
            path = os.path.join(output_dir, f"geocoded_customers_{timestamp}.json")
            results["json"] = export_to_json(df, path)

        elif fmt == "xlsx":
            path = os.path.join(output_dir, f"geocoded_customers_{timestamp}.xlsx")
            results["xlsx"] = export_to_excel(df, path)

    log.info(f"\n✅ Export complete! Files saved in: {output_dir}/")
    for fmt, path in results.items():
        log.info(f"   {fmt.upper():>5}: {path}")

    return results