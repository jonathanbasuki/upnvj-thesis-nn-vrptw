"""
STEP 1: Data Cleaning Pipeline
  - Text normalisation
  - Abbreviation expansion
  - Support "/" for alternative name
  - Address normalisation
  - Fuzzy deduplication
  - Debug reporting
"""
import re
import pandas as pd
from typing import List, Tuple
from config import CFG
from utils.logger import get_logger
from utils.fuzzy import find_duplicates, find_duplicates_scalable

log = get_logger("Cleaning")

# 1. TEXT NORMALISATION
def normalise_text(text: str) -> str:
    """Uppercase, strip underscores/symbols, collapse whitespace."""
    if not isinstance(text, str):
        return ""
    
    text = text.upper()
    text = text.replace("_", " ")
    text = re.sub(r"[^\w\s/.,\-()]", " ", text)
    text = re.sub(r"\s{2,}", " ", text).strip()

    return text

# 2. ABBREVIATION EXPANSION
def expand_abbreviations(text: str) -> str:
    """Replace APT→APOTEK, TO→TOKO OBAT, etc."""
    for pattern, replacement in CFG.ABBREVIATION_MAP.items():
        text = re.sub(pattern, replacement, text)

    return text.strip()

# 3. PARSE CUSTOMER NAME (handle "/" as alternative name)
def _detect_suffix_type(token: str) -> str:
    """Return the business-type keyword if token is an abbreviation."""
    mapping = {
        "APT": "APOTEK",
        "APOTEK": "APOTEK",
        "TO": "TOKO OBAT",
        "TOKO": "TOKO OBAT",
        "RS": "RUMAH SAKIT",
        "RUMAH": "RUMAH SAKIT",
        "PBF": "PEDAGANG BESAR FARMASI",
        "KL": "KLINIK",
        "KLINIK": "KLINIK",
    }

    return mapping.get(token.upper(), "")

def _parse_single_name(segment: str) -> str:
    """
    Parse a single store name and move business type to the front.
    Example: 'SARI BERKAH APT' → 'APOTEK SARI BERKAH'
    """
    segment = segment.strip()
    tokens = segment.split()

    if not tokens:
        return segment

    # Check last token for business type
    btype = _detect_suffix_type(tokens[-1])

    if btype:
        name_part = " ".join(tokens[:-1])

        return f"{btype} {name_part}".strip()

    # Check first token for business type
    btype = _detect_suffix_type(tokens[0])

    if btype:
        name_part = " ".join(tokens[1:])

        # Handle two-word prefix "TOKO OBAT"
        if tokens[0].upper() == "TOKO" and len(tokens) > 1 and tokens[1].upper() == "OBAT":
            name_part = " ".join(tokens[2:])

        return f"{btype} {name_part}".strip()

    return expand_abbreviations(segment)

def parse_customer_name(row: pd.Series) -> pd.Series:
    """
    Parse customer name. If "/" is present it indicates an alternative name,
    NOT a separate customer row.

    Example:
      "AMANAH_JAKARTA BARAT TO / SARI BERKAH APT"
      → customer_cleaned:      "TOKO OBAT AMANAH JAKARTA BARAT"
      → customer_alt_name:     "APOTEK SARI BERKAH"
      → customer_search_names: ["TOKO OBAT AMANAH JAKARTA BARAT", "APOTEK SARI BERKAH"]

    Always returns 1 row, no splitting.
    """
    raw = str(row.get("customer", ""))
    normalised = normalise_text(raw)

    new_row = row.copy()

    if "/" not in normalised:
        # Single name, no alternatives
        cleaned = _parse_single_name(expand_abbreviations(normalised))
        new_row["customer_cleaned"] = cleaned
        new_row["customer_alt_name"] = None
        new_row["customer_search_names"] = [cleaned]
    else:
        # "/" present → treat each part as an alternative name
        parts = [p.strip() for p in normalised.split("/")]

        # Parse each segment individually
        parsed_names = []

        for part in parts:
            parsed = _parse_single_name(expand_abbreviations(part))
            
            if parsed:
                parsed_names.append(parsed)

        if len(parsed_names) >= 2:
            # First name = primary, rest = alternatives
            new_row["customer_cleaned"] = parsed_names[0]
            new_row["customer_alt_name"] = " / ".join(parsed_names[1:])
            new_row["customer_search_names"] = parsed_names
        elif len(parsed_names) == 1:
            new_row["customer_cleaned"] = parsed_names[0]
            new_row["customer_alt_name"] = None
            new_row["customer_search_names"] = parsed_names
        else:
            # Fallback: use raw normalised text
            new_row["customer_cleaned"] = normalised
            new_row["customer_alt_name"] = None
            new_row["customer_search_names"] = [normalised]

        if CFG.DEBUG:
            log.debug(f"  ALT NAMES: \"{raw}\"")
            log.debug(f"    Primary:     \"{new_row['customer_cleaned']}\"")
            log.debug(f"    Alternative: \"{new_row['customer_alt_name']}\"")

    return new_row

# 4. ADDRESS CLEANING
def clean_address(address: str) -> str:
    """Normalise address field: fix typos, expand abbreviations, etc."""
    if not isinstance(address, str):
        return ""
    
    addr = address.upper().strip()

    # Apply normalisation map from config
    for pattern, replacement in CFG.ADDRESS_NORMALIZATION.items():
        addr = re.sub(pattern, replacement, addr)

    # Fix digit zero mistakenly used as letter O (e.g. KEB0N → KEBON)
    addr = re.sub(r'(?<=[A-Z])0(?=[A-Z])', 'O', addr)

    # Collapse whitespace
    addr = re.sub(r"\s{2,}", " ", addr).strip()

    return addr

# 5. DEDUPLICATION (FUZZY)
def deduplicate(df: pd.DataFrame) -> pd.DataFrame:
    """Remove near-duplicate rows based on name + address fuzzy similarity."""
    records = df.to_dict("records")

    n = len(records)

    # Use scalable algorithm for large datasets
    if n > 600:
        dups = find_duplicates_scalable(
            records, ["customer_cleaned", "address_cleaned"],
            threshold=CFG.FUZZY_DEDUP_THRESHOLD
        )
    else:
        dups = find_duplicates(
            records, ["customer_cleaned", "address_cleaned"],
            threshold=CFG.FUZZY_DEDUP_THRESHOLD
        )

    drop_indices = set()

    for a, b, score in dups:
        if CFG.DEBUG:
            log.debug(
                f"  DUP ({score:.0f}%): "
                f"\"{records[a].get('customer_cleaned', '')}\" "
                f"↔ \"{records[b].get('customer_cleaned', '')}\""
            )

        # Keep first occurrence, drop second
        drop_indices.add(b)

    before = len(df)
    df_clean = df.drop(index=list(drop_indices)).reset_index(drop=True)
    after = len(df_clean)

    log.info(f"Deduplication: {before} → {after} (removed {before - after})")

    return df_clean

# 6. MASTER PIPELINE
def clean_pipeline(df: pd.DataFrame) -> pd.DataFrame:
    """
    Full cleaning pipeline:
      normalise → expand → parse names → address clean → dedup
    """
    log.info(f"STEP 1: DATA CLEANING  ({len(df)} rows)")

    # 6a. Parse customer names — "/" treated as alternative, no row splitting
    processed_rows = []
    alt_name_count = 0

    for _, row in df.iterrows():
        new_row = parse_customer_name(row)

        if new_row.get("customer_alt_name"):
            alt_name_count += 1

        processed_rows.append(new_row)

    df_processed = pd.DataFrame(processed_rows).reset_index(drop=True)
    log.info(
        f"Name parsing: {len(df)} rows "
        f"({alt_name_count} with alternative names, NO split)"
    )

    # 6b. Clean address column
    df_processed["address_cleaned"] = df_processed["address"].apply(clean_address)

    if CFG.DEBUG:
        for _, r in df_processed.iterrows():
            alt = r.get("customer_alt_name", "")
            alt_str = f"  (alt: {alt})" if alt else ""
            log.debug(f"  BEFORE: {r.get('customer', '')[:60]}")
            log.debug(f"  AFTER : {r.get('customer_cleaned', '')[:40]}{alt_str}")
            log.debug(f"  ADDR  : {r.get('address_cleaned', '')[:60]}")

    # 6c. Remove duplicates
    df_final = deduplicate(df_processed)

    log.info(f"Cleaning complete: {len(df_final)} rows ready for geocoding.")

    return df_final