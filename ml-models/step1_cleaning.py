"""
STEP 1: Data Cleaning Pipeline
    - Text normalisation
    - Abbreviation expansion
    - Multi-customer row splitting
    - Address normalisation
    - Fuzzy deduplication
    - Debug reporting
"""
import re
import copy
import pandas as pd
from typing import List, Tuple
from config import CFG
from utils.logger import get_logger
from utils.fuzzy import find_duplicates, find_duplicates_scalable

log = get_logger("Cleaning")

# 1.  TEXT NORMALISATION
def normalise_text(text: str) -> str:
    """Uppercase, strip underscores/symbols, collapse whitespace."""
    if not isinstance(text, str):
        return ""
    
    text = text.upper()
    text = text.replace("_", " ")
    text = re.sub(r"[^\w\s/.,\-()]", " ", text)
    text = re.sub(r"\s{2,}", " ", text).strip()

    return text

# 2.  ABBREVIATION EXPANSION
def expand_abbreviations(text: str) -> str:
    """Replace APT→APOTEK, TO→TOKO OBAT, etc."""
    for pattern, replacement in CFG.ABBREVIATION_MAP.items():
        text = re.sub(pattern, replacement, text)
        
    return text.strip()

# 3.  SPLIT MULTI-CUSTOMER ROWS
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

def _parse_location_segment(segment: str) -> str:
    """
    Given something like 'SARI BERKAH APT', return 'APOTEK SARI BERKAH'.
    Moves the business type to the front and expands it.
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

    # Check first token
    btype = _detect_suffix_type(tokens[0])
    if btype:
        name_part = " ".join(tokens[1:])
        if tokens[0].upper() == "TOKO" and len(tokens) > 1 and tokens[1].upper() == "OBAT":
            name_part = " ".join(tokens[2:])
        return f"{btype} {name_part}".strip()

    return expand_abbreviations(segment)

def split_multi_customers(row: pd.Series) -> List[pd.Series]:
    """
    If customer field contains '/' → split into separate rows,
    each sharing the same address.
    
    Example:
        "AMANAH_JAKARTA BARAT TO / SARI BERKAH APT"
        → "TOKO OBAT AMANAH JAKARTA BARAT"
        → "APOTEK SARI BERKAH"
    """
    raw = str(row.get("customer", ""))
    normalised = normalise_text(raw)

    if "/" not in normalised:
        new_row = row.copy()
        new_row["customer_cleaned"] = _parse_location_segment(
            expand_abbreviations(normalised)
        )

        return [new_row]

    # Split logic
    # Detect the *location part* shared across the slash.
    # Pattern: "NAME1 LOCATION TYPE1 / NAME2 TYPE2"
    # We try to detect a city-name token that belongs to the first segment.

    parts = [p.strip() for p in normalised.split("/")]
    results = []

    for idx, part in enumerate(parts):
        new_row = row.copy()
        cleaned = _parse_location_segment(expand_abbreviations(part))
        
        new_row["customer_cleaned"] = cleaned
        new_row["customer_initial"] = f"{row.get('customer_initial', '')}_{idx+1}"
        
        results.append(new_row)

    if CFG.DEBUG:
        log.debug(f"  SPLIT: \"{raw}\"")

        for r in results:
            log.debug(f"    → \"{r['customer_cleaned']}\"")

    return results

# 4.  ADDRESS CLEANING
def clean_address(address: str) -> str:
    """Normalise address field: fix typos, expand abbreviations, etc."""
    if not isinstance(address, str):
        return ""
    
    addr = address.upper().strip()

    # Apply normalisation map
    for pattern, replacement in CFG.ADDRESS_NORMALIZATION.items():
        addr = re.sub(pattern, replacement, addr)

    # Fix zero-for-O pattern globally  (e.g., KEB0N → KEBON)
    # Heuristic: digit surrounded by letters
    addr = re.sub(r'(?<=[A-Z])0(?=[A-Z])', 'O', addr)

    # Collapse whitespace
    addr = re.sub(r"\s{2,}", " ", addr).strip()
    return addr

# 5.  DEDUPLICATION (FUZZY)
def deduplicate(df: pd.DataFrame) -> pd.DataFrame:
    """Remove near-duplicate rows based on name + address fuzzy similarity."""
    records = df.to_dict("records")

    n = len(records)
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

        drop_indices.add(b)          # keep first occurrence

    before = len(df)
    df_clean = df.drop(index=list(drop_indices)).reset_index(drop=True)
    after = len(df_clean)

    log.info(f"Deduplication: {before} → {after} (removed {before - after})")
    
    return df_clean

# 6.  MASTER PIPELINE
def clean_pipeline(df: pd.DataFrame) -> pd.DataFrame:
    """
    Full cleaning pipeline:
        normalise → expand → split → address clean → dedup
    """
    log.info(f"STEP 1: DATA CLEANING  ({len(df)} rows)")

    # 6a. Normalise + expand + split
    expanded_rows: List[pd.Series] = []
    split_count = 0
    for _, row in df.iterrows():
        rows = split_multi_customers(row)
        if len(rows) > 1:
            split_count += 1
        expanded_rows.extend(rows)

    df_expanded = pd.DataFrame(expanded_rows).reset_index(drop=True)
    log.info(f"Row expansion: {len(df)} → {len(df_expanded)}  (splits: {split_count})")

    # If customer_cleaned was not created (no slash), add it
    if "customer_cleaned" not in df_expanded.columns:
        df_expanded["customer_cleaned"] = df_expanded["customer"].apply(
            lambda x: _parse_location_segment(expand_abbreviations(normalise_text(x)))
        )

    # 6b. Address cleaning
    df_expanded["address_cleaned"] = df_expanded["address"].apply(clean_address)

    if CFG.DEBUG:
        sample = df_expanded.head(5)
        for _, r in sample.iterrows():
            log.debug(
                f"  BEFORE: {r.get('customer', '')[:60]}  |  {r.get('address', '')[:60]}"
            )
            log.debug(
                f"  AFTER : {r.get('customer_cleaned', '')[:60]}  |  "
                f"{r.get('address_cleaned', '')[:60]}"
            )
            log.debug("  ─────")

    # 6c. Dedup
    df_final = deduplicate(df_expanded)

    log.info(f"Cleaning complete: {len(df_final)} rows ready for geocoding.")
    
    return df_final