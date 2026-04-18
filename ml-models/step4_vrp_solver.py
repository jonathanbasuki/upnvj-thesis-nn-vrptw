"""
STEP 4: VRP with Time Windows using Google OR-Tools
  - Depot start / end
  - Per-customer time windows (from opening hours)
  - Travel times from Distance Matrix API (with traffic)
  - Service time per stop
  - Sequential stop numbering
  - Departure time calculation
"""
import numpy as np
import pandas as pd
import random
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional
from ortools.constraint_solver import routing_enums_pb2 as enums, pywrapcp
from config import CFG
from utils.logger import get_logger

log = get_logger("VRP")

# HELPER: Parse opening hours
def parse_time_window(
    opening_hours: Optional[list],
    default_open: str = CFG.DEFAULT_OPEN,
    default_close: str = CFG.DEFAULT_CLOSE,
) -> Tuple[int, int]:
    """
    Parse Google-style weekday_text list → (open_min, close_min) for today.
    Falls back to config defaults.
    Returns minutes since midnight.
    """
    def hhmm_to_min(s: str) -> int:
        parts = s.strip().split(":")

        return int(parts[0]) * 60 + int(parts[1])

    if opening_hours and isinstance(opening_hours, list):
        today_idx = datetime.now().weekday()  # 0=Mon

        for entry in opening_hours:
            try:
                _, times = entry.split(":", 1)

                if "–" in times or "-" in times:
                    sep = "–" if "–" in times else "-"
                    open_s, close_s = times.split(sep)
                    return hhmm_to_min(open_s), hhmm_to_min(close_s)
            except (ValueError, IndexError):
                continue

    return hhmm_to_min(default_open), hhmm_to_min(default_close)

def _format_time(minutes) -> str:
    """Convert minutes since midnight → HH:MM string."""
    minutes = int(minutes)

    return f"{minutes // 60:02d}:{minutes % 60:02d}"

# BUILD TIME MATRIX via Google Distance Matrix API
def build_time_matrix_api(
    locations: List[Tuple[float, float]],
    gmaps_client,
) -> np.ndarray:
    n = len(locations)
    time_matrix = np.zeros((n, n))
    chunk = 10

    from tqdm import tqdm

    for i_start in tqdm(range(0, n, chunk), desc="Distance Matrix"):
        i_end = min(i_start + chunk, n)
        origins = [
            f"{locations[i][0]},{locations[i][1]}"
            for i in range(i_start, i_end)
        ]

        for j_start in range(0, n, chunk):
            j_end = min(j_start + chunk, n)
            destinations = [
                f"{locations[j][0]},{locations[j][1]}"
                for j in range(j_start, j_end)
            ]

            params = {
                "origins": origins,
                "destinations": destinations,
                "mode": "driving",
                "language": "id",
            }
            
            if CFG.USE_LIVE_TRAFFIC:
                params["departure_time"] = "now"
                params["traffic_model"] = "best_guess"

            try:
                resp = gmaps_client.distance_matrix(**params)
                for ii, row in enumerate(resp["rows"]):
                    for jj, elem in enumerate(row["elements"]):
                        if elem["status"] == "OK":
                            dur = elem.get(
                                "duration_in_traffic",
                                elem.get("duration", {})
                            )
                            seconds = dur.get("value", 0)
                            time_matrix[i_start + ii][j_start + jj] = \
                                seconds / 60.0
                        else:
                            # Fallback to haversine if API element fails
                            from step3_clustering import haversine

                            d = haversine(
                                locations[i_start + ii][0],
                                locations[i_start + ii][1],
                                locations[j_start + jj][0],
                                locations[j_start + jj][1],
                            )
                            time_matrix[i_start + ii][j_start + jj] = \
                                (d / CFG.SPEED_KMH_FALLBACK) * 60
            except Exception as e:
                # Fallback to haversine for entire chunk on API error
                log.warning(f"[!] Distance Matrix API error: {e}")

                from step3_clustering import haversine

                for ii in range(i_start, i_end):
                    for jj in range(j_start, j_end):
                        d = haversine(
                            locations[ii][0], locations[ii][1],
                            locations[jj][0], locations[jj][1]
                        )
                        time_matrix[ii][jj] = (d / CFG.SPEED_KMH_FALLBACK) * 60

    return time_matrix

def build_time_matrix_fallback(
    locations: List[Tuple[float, float]],
) -> np.ndarray:
    """Haversine / average-speed fallback — no API needed."""
    from step3_clustering import haversine

    n = len(locations)
    mat = np.zeros((n, n))

    for i in range(n):
        for j in range(n):
            if i != j:
                d = haversine(
                    locations[i][0], locations[i][1],
                    locations[j][0], locations[j][1]
                )
                mat[i][j] = (d / CFG.SPEED_KMH_FALLBACK) * 60

    return mat


# DISTANCE MATRIX (km) for evaluation
def build_distance_matrix_api(
    locations: List[Tuple[float, float]],
    gmaps_client,
) -> np.ndarray:
    """Returns matrix of distances in KM."""
    n = len(locations)
    dist_matrix = np.zeros((n, n))
    chunk = 10

    for i_start in range(0, n, chunk):
        i_end = min(i_start + chunk, n)
        origins = [
            f"{locations[i][0]},{locations[i][1]}"
            for i in range(i_start, i_end)
        ]

        for j_start in range(0, n, chunk):
            j_end = min(j_start + chunk, n)
            destinations = [
                f"{locations[j][0]},{locations[j][1]}"
                for j in range(j_start, j_end)
            ]

            try:
                resp = gmaps_client.distance_matrix(
                    origins=origins,
                    destinations=destinations,
                    mode="driving",
                    language="id",
                )

                for ii, row in enumerate(resp["rows"]):
                    for jj, elem in enumerate(row["elements"]):
                        if elem["status"] == "OK":
                            meters = elem["distance"]["value"]
                            dist_matrix[i_start + ii][j_start + jj] = \
                                meters / 1000.0
            except Exception as e:
                # Fallback to haversine on API error
                from step3_clustering import haversine

                for ii in range(i_start, i_end):
                    for jj in range(j_start, j_end):
                        dist_matrix[ii][jj] = haversine(
                            locations[ii][0], locations[ii][1],
                            locations[jj][0], locations[jj][1]
                        )

    return dist_matrix

# VRP SOLVER — per route cluster
class VRPSolver:
    """
    Solves a CVRPTW (Capacitated VRP with Time Windows) for a single
    route cluster.
    """
    def __init__(
        self,
        time_matrix: np.ndarray,
        distance_matrix: np.ndarray,
        time_windows: List[Tuple[int, int]],
        service_times: List[int],
        num_vehicles: int = 1,
        depot_index: int = 0,
    ):
        self.time_matrix = time_matrix
        self.distance_matrix = distance_matrix
        self.time_windows = time_windows
        self.service_times = service_times
        self.num_vehicles = num_vehicles
        self.depot = depot_index
        self.n = len(time_matrix)

    def solve(self) -> Optional[Dict]:
        manager = pywrapcp.RoutingIndexManager(
            self.n, self.num_vehicles, self.depot
        )
        routing = pywrapcp.RoutingModel(manager)

        # Transit callback: travel time + service time at origin node
        def time_callback(from_index, to_index):
            from_node = manager.IndexToNode(from_index)
            to_node = manager.IndexToNode(to_index)
            travel = int(self.time_matrix[from_node][to_node])
            service = self.service_times[from_node]

            return travel + service

        transit_cb_index = routing.RegisterTransitCallback(time_callback)
        routing.SetArcCostEvaluatorOfAllVehicles(transit_cb_index)

        # Time dimension with slack for waiting
        MAX_TIME = 24 * 60  # 1440 minutes
        routing.AddDimension(
            transit_cb_index,
            60,            # allow waiting up to 60 min
            MAX_TIME,      # max cumulative time
            False,
            "Time",
        )
        time_dim = routing.GetDimensionOrDie("Time")

        # Apply time windows to each node
        for node in range(self.n):
            index = manager.NodeToIndex(node)
            tw_open, tw_close = self.time_windows[node]
            time_dim.CumulVar(index).SetRange(tw_open, tw_close)

        # Minimise total time across all vehicles
        for v in range(self.num_vehicles):
            start = routing.Start(v)
            end = routing.End(v)
            time_dim.CumulVar(start).SetRange(
                self.time_windows[self.depot][0],
                self.time_windows[self.depot][1],
            )
            routing.AddVariableMinimizedByFinalizer(time_dim.CumulVar(end))
            routing.AddVariableMinimizedByFinalizer(time_dim.CumulVar(start))

        # Distance callback for route distance evaluation
        def dist_callback(from_index, to_index):
            from_node = manager.IndexToNode(from_index)
            to_node = manager.IndexToNode(to_index)

            return int(self.distance_matrix[from_node][to_node] * 1000)

        dist_cb_index = routing.RegisterTransitCallback(dist_callback)
        routing.AddDimension(
            dist_cb_index,
            0,
            int(CFG.MAX_ROUTE_DISTANCE_KM * 1000 * 2),
            True,
            "Distance",
        )

        # Search parameters
        search_params = pywrapcp.DefaultRoutingSearchParameters()
        search_params.first_solution_strategy = (
            enums.FirstSolutionStrategy.PATH_CHEAPEST_ARC
        )
        search_params.local_search_metaheuristic = (
            enums.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        )
        search_params.time_limit.FromSeconds(CFG.MAX_SOLVER_TIME_SEC)

        # Run solver
        solution = routing.SolveWithParameters(search_params)

        if not solution:
            log.warning("[X]VRP solver found no solution for this cluster")

            return None

        return self._extract_solution(manager, routing, solution, time_dim)

    def _extract_solution(self, manager, routing, solution, time_dim) -> Dict:
        routes = []
        arrival_times = []
        elapsed_times = []            # minutes elapsed since depot departure (relative)
        route_service_times = []      # service time per stop per route
        total_dist = 0.0
        total_time = 0.0

        dist_dim = routing.GetDimensionOrDie("Distance")

        for v in range(self.num_vehicles):
            route = []
            times = []
            services = []             # service time per node
            index = routing.Start(v)

            while not routing.IsEnd(index):
                node = manager.IndexToNode(index)
                t = solution.Value(time_dim.CumulVar(index))
                route.append(node)
                times.append(t)
                services.append(self.service_times[node])
                index = solution.Value(routing.NextVar(index))

            # Append final depot node
            node = manager.IndexToNode(index)
            t = solution.Value(time_dim.CumulVar(index))
            route.append(node)
            times.append(t)
            services.append(self.service_times[node])   # depot service = 0

            if len(route) > 2:   # skip trivial empty routes
                # Strip any intermediate depot visits
                clean_route = [route[0]]
                clean_times = [times[0]]
                clean_services = [services[0]]

                for i in range(1, len(route) - 1):
                    if route[i] != 0:
                        clean_route.append(route[i])
                        clean_times.append(times[i])
                        clean_services.append(services[i])

                clean_route.append(route[-1])
                clean_times.append(times[-1])
                clean_services.append(services[-1])

                if len(clean_route) > 2:
                    depot_departure = clean_times[0]
                    clean_elapsed = [t - depot_departure for t in clean_times]

                    routes.append(clean_route)
                    arrival_times.append(clean_times)
                    elapsed_times.append(clean_elapsed)
                    route_service_times.append(clean_services)

                    end_idx = routing.End(v)
                    d_val = solution.Value(dist_dim.CumulVar(end_idx))
                    total_dist += d_val / 1000.0
                    total_time += (clean_times[-1] - clean_times[0])

        return {
            "routes": routes,
            "arrival_times": arrival_times,
            "elapsed_times": elapsed_times,
            "service_times": route_service_times,
            "total_distance_km": total_dist,
            "total_time_min": total_time,
            "status": "OPTIMAL" if routing.status() == 1 else "FEASIBLE",
        }

# ORCHESTRATOR: Solve VRP per cluster
def solve_all_routes(
    df: pd.DataFrame,
    gmaps_client=None,
) -> Tuple[List[Dict], pd.DataFrame]:
    """
    For each route_cluster:
      1. Prepend depot
      2. Build time & distance matrices
      3. Solve VRPTW
      4. Collect results with service times
    """
    all_solutions = []
    route_assignments = {}

    clusters = sorted(df["route_cluster"].unique())

    for cluster_id in clusters:
        log.info(f"[+] Solving cluster {cluster_id}")
        cluster_df = df[df["route_cluster"] == cluster_id].reset_index(drop=True)

        # Prepend depot as node index 0
        depot_loc = (CFG.DEPOT_LAT, CFG.DEPOT_LNG)
        customer_locs = list(zip(cluster_df["lat"], cluster_df["lng"]))
        locations = [depot_loc] + customer_locs

        # Build time and distance matrices
        if gmaps_client:
            time_mat = build_time_matrix_api(locations, gmaps_client)
            dist_mat = build_distance_matrix_api(locations, gmaps_client)
        else:
            time_mat = build_time_matrix_fallback(locations)
            
            from step3_clustering import build_distance_matrix_haversine
            
            dist_mat = build_distance_matrix_haversine(locations)

        # Build time windows: depot first, then each customer
        depot_tw = parse_time_window(None, CFG.DEPOT_OPEN, CFG.DEPOT_CLOSE)
        time_windows = [depot_tw]

        for _, row in cluster_df.iterrows():
            tw = parse_time_window(row.get("opening_hours"))
            time_windows.append(tw)

        # Service times per stop:
        # Priority 1 — from "service_time" column in CSV if available
        # Priority 2 — average of SERVICE_TIME_MIN and SERVICE_TIME_MAX from config
        service_times = [0]   # depot always 0 minutes

        for i in range(len(cluster_df)):
            row = cluster_df.iloc[i]

            if "service_time" in cluster_df.columns and pd.notna(row.get("service_time")):
                st = int(row["service_time"])
            else:
                st = (CFG.SERVICE_TIME_MIN + CFG.SERVICE_TIME_MAX) // 2
            
            service_times.append(st)

        log.debug(f"    [-] Service times: depot=0, customers={service_times[1:]}")

        # Run solver for this cluster
        solver = VRPSolver(
            time_matrix=time_mat,
            distance_matrix=dist_mat,
            time_windows=time_windows,
            service_times=service_times,
            num_vehicles=max(1, len(cluster_df) // CFG.MAX_STOPS_PER_ROUTE + 1),
            depot_index=0,
        )
        result = solver.solve()

        if result:
            result["cluster_id"] = cluster_id
            result["customer_data"] = cluster_df.to_dict("records")
            all_solutions.append(result)

            # Map solution back to customers, including service and departure times
            for route_idx, (route, times, elapsed, services) in enumerate(
                zip(
                    result["routes"],
                    result["arrival_times"],
                    result["elapsed_times"],
                    result["service_times"],
                )
            ):
                customer_stop_num = 0

                for node, arr_time, elp_time, svc_time in zip(route, times, elapsed, services):
                    if node == 0:
                        continue    # skip depot node

                    customer_stop_num += 1
                    cust_idx = node - 1
                    orig_idx = cluster_df.index[cust_idx]

                    # departure = arrival + service time
                    departure_min = int(arr_time) + int(svc_time)
                    elapsed_departure = int(elp_time) + int(svc_time)

                    route_assignments[orig_idx] = {
                        "global_route": f"{cluster_id}_{route_idx+1}",
                        "stop_order": customer_stop_num,
                        "arrival_min": int(arr_time),
                        "arrival_time": _format_time(arr_time),
                        "elapsed_arrival_min": int(elp_time),
                        "service_time_min": int(svc_time),
                        "departure_min": departure_min,
                        "departure_time": _format_time(departure_min),
                        "elapsed_departure_min": elapsed_departure,
                    }

            # Log route timeline summary
            log.info(
                f"    [-] Cluster {cluster_id}: {len(result['routes'])} routes, "
                f"{result['total_distance_km']:.1f} km, "
                f"{result['total_time_min']:.0f} min"
            )

            for route_idx, (route, times, elapsed, services) in enumerate(
                zip(
                    result["routes"],
                    result["arrival_times"],
                    result["elapsed_times"],
                    result["service_times"],
                )
            ):
                route_name = f"{cluster_id}_{route_idx+1}"
                log.info(f"        [+] Route {route_name}:")
                customer_num = 0

                for node, arr, elp, svc in zip(route, times, elapsed, services):
                    if node == 0:
                        log.info(f"            #0 DEPOT          @ {_format_time(arr)} (T+0 min)")
                    else:
                        customer_num += 1
                        dep = int(arr) + int(svc)
                        elp_dep = int(elp) + int(svc)
                        cust_idx = node - 1
                        cust_name = cluster_df.iloc[cust_idx].get(
                            "customer_cleaned", "?"
                        )[:30]
                        log.info(
                            f"            #{customer_num} {cust_name:<30s} "
                            f"| Arrive: {_format_time(arr)} (T+{int(elp)} min) "
                            f"| Service: {int(svc):2d} min "
                            f"| Depart: {_format_time(dep)} (T+{elp_dep} min)"
                        )
        else:
            log.warning(f"[X] Cluster {cluster_id}: no solution")

    # Merge all route assignment columns back into the main DataFrame
    for col in [
        "global_route", "stop_order",
        "arrival_min", "arrival_time",
        "elapsed_arrival_min",
        "service_time_min",
        "departure_min", "departure_time",
        "elapsed_departure_min",
    ]:
        df[col] = None

    for idx, data in route_assignments.items():
        for col, val in data.items():
            df.at[idx, col] = val

    log.info(f"[V] VRP complete: {len(all_solutions)} clusters solved")

    return all_solutions, df