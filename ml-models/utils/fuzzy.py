"""
Fuzzy matching utilities using rapidfuzz.
"""
from rapidfuzz import fuzz
from typing import List, Tuple

def find_duplicates(
    records: List[dict],
    key_fields: List[str],
    threshold: int = 90,
) -> List[Tuple[int, int, float]]:
    """
    Returns list of (idx_a, idx_b, score) pairs above threshold.
    """
    combined = []
    
    for rec in records:
        text = " ".join(str(rec.get(k, "")) for k in key_fields)
        combined.append(text.upper())

    duplicates = []
    n = len(combined)

    for i in range(n):
        for j in range(i + 1, n):
            score = fuzz.token_sort_ratio(combined[i], combined[j])
            if score >= threshold:
                duplicates.append((i, j, score))

    return duplicates

def find_duplicates_scalable(
    records: List[dict],
    key_fields: List[str],
    threshold: int = 90,
    batch_size: int = 500,
) -> List[Tuple[int, int, float]]:
    """
    Scalable O(n·batch) dedup for 1000+ records.
    Uses bucket pre-filtering by first 3 chars to cut comparisons.
    """
    from collections import defaultdict

    combined = []
    for rec in records:
        text = " ".join(str(rec.get(k, "")) for k in key_fields).upper()
        combined.append(text)

    # Bucket by first 3 characters of each word for coarse filtering
    buckets: dict = defaultdict(set)
    for idx, text in enumerate(combined):
        tokens = text.split()
        for tok in tokens:
            prefix = tok[:3]
            buckets[prefix].add(idx)

    seen_pairs = set()
    duplicates = []

    for prefix, indices in buckets.items():
        indices_list = sorted(indices)
        for ii in range(len(indices_list)):
            for jj in range(ii + 1, len(indices_list)):
                a, b = indices_list[ii], indices_list[jj]
                if (a, b) in seen_pairs:
                    continue
                seen_pairs.add((a, b))
                score = fuzz.token_sort_ratio(combined[a], combined[b])
                if score >= threshold:
                    duplicates.append((a, b, score))

    return duplicates