"""
STEP 3: Nearest-Neighbor / Distance-Based Clustering
  - NOT pure KMeans
  - Builds realistic delivery groups based on road proximity
"""
import numpy as np
import pandas as pd
from typing import List, Dict, Tuple
from math import radians, sin, cos, sqrt, atan2
from config import CFG
from utils.logger import get_logger

log = get_logger("Clustering")

# Haversine distance (km)
def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    φ1, φ2 = radians(lat1), radians(lat2)
    Δφ = radians(lat2 - lat1)
    Δλ = radians(lon2 - lon1)
    a = sin(Δφ / 2) ** 2 + cos(φ1) * cos(φ2) * sin(Δλ / 2) ** 2

    return R * 2 * atan2(sqrt(a), sqrt(1 - a))

def build_distance_matrix_haversine(coords: List[Tuple[float, float]]) -> np.ndarray:
    """Pairwise haversine matrix (km)."""
    n = len(coords)
    mat = np.zeros((n, n))

    for i in range(n):
        for j in range(i + 1, n):
            d = haversine(
                coords[i][0], coords[i][1],
                coords[j][0], coords[j][1]
            )
            mat[i][j] = d
            mat[j][i] = d

    return mat

# Method 1: Nearest-Neighbor Cluster Builder
def nearest_neighbor_clustering(
    df: pd.DataFrame,
    depot_lat: float = CFG.DEPOT_LAT,
    depot_lng: float = CFG.DEPOT_LNG,
    max_stops: int = CFG.MAX_STOPS_PER_ROUTE,
    max_dist_km: float = CFG.MAX_ROUTE_DISTANCE_KM,
) -> pd.DataFrame:
    """
    Greedy nearest-neighbor route builder:
      1. Start at depot
      2. Pick nearest unvisited customer
      3. Continue until max_stops or max cumulative distance
      4. Start new route
    """
    log.info("[+] CLUSTERING (nearest-neighbor)")

    coords = list(zip(df["lat"].values, df["lng"].values))
    n = len(coords)
    visited = [False] * n
    route_labels = [None] * n
    route_id = 0

    while not all(visited):
        current_lat, current_lng = depot_lat, depot_lng
        stops_in_route = 0
        cumulative_dist = 0.0
        route_id += 1

        while stops_in_route < max_stops:
            # Find nearest unvisited customer from current position
            best_idx = -1
            best_dist = float("inf")

            for i in range(n):
                if visited[i]:
                    continue

                d = haversine(
                    current_lat, current_lng,
                    coords[i][0], coords[i][1]
                )
                
                if d < best_dist:
                    best_dist = d
                    best_idx = i

            if best_idx == -1:
                break    # all visited

            # Check if adding this stop exceeds the max distance constraint
            dist_back_to_depot = haversine(
                coords[best_idx][0], coords[best_idx][1],
                depot_lat, depot_lng
            )
            if cumulative_dist + best_dist + dist_back_to_depot > max_dist_km:
                break

            # Assign stop to current route
            visited[best_idx] = True
            route_labels[best_idx] = route_id
            cumulative_dist += best_dist
            current_lat, current_lng = coords[best_idx]
            stops_in_route += 1

        log.debug(
            f"[+] Route {route_id}: {stops_in_route} stops, "
            f"~{cumulative_dist:.1f} km (air)"
        )

    df = df.copy()
    df["route_cluster"] = route_labels
    num_routes = df["route_cluster"].nunique()

    log.info(f"[V] Formed {num_routes} route clusters for {n} customers")

    return df

# Method 2: Distance-based Grouping (DBSCAN-like seed + merge)
def distance_based_grouping(
    df: pd.DataFrame,
    radius_km: float = 5.0,
    max_stops: int = CFG.MAX_STOPS_PER_ROUTE,
) -> pd.DataFrame:
    """
    Seed-expand clusters: pick the densest unvisited point,
    expand within `radius_km`, cap at max_stops.
    """
    log.info("[+] CLUSTERING (distance-based grouping)")

    coords = list(zip(df["lat"].values, df["lng"].values))
    n = len(coords)
    dist_mat = build_distance_matrix_haversine(coords)
    visited = [False] * n
    route_labels = [None] * n
    route_id = 0

    while not all(visited):
        # Pick seed: unvisited point with the most neighbours within radius
        best_seed = -1
        best_count = -1
        
        for i in range(n):
            if visited[i]:
                continue

            count = sum(
                1 for j in range(n)
                if not visited[j] and dist_mat[i][j] <= radius_km
            )

            if count > best_count:
                best_count = count
                best_seed = i

        if best_seed == -1:
            break

        route_id += 1

        # Gather neighbours sorted by distance from seed, capped at max_stops
        neighbours = [
            (j, dist_mat[best_seed][j])
            for j in range(n)
            if not visited[j] and dist_mat[best_seed][j] <= radius_km
        ]
        neighbours.sort(key=lambda x: x[1])
        neighbours = neighbours[:max_stops]

        for j, d in neighbours:
            visited[j] = True
            route_labels[j] = route_id

        log.debug(f"  [-] Route {route_id}: {len(neighbours)} stops, seed={best_seed}")

    df = df.copy()
    df["route_cluster"] = route_labels
    num_routes = df["route_cluster"].nunique()
    log.info(f"[V] Formed {num_routes} route clusters for {n} customers")

    return df

# Public entry point
def cluster_customers(df: pd.DataFrame) -> pd.DataFrame:
    """Dispatch to configured clustering method."""
    if CFG.CLUSTER_SEED_METHOD == "nearest_neighbor":
        return nearest_neighbor_clustering(df)
    else:
        return distance_based_grouping(df)