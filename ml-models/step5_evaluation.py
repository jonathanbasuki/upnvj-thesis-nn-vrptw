"""
STEP 5: Route Evaluation Metrics
  - Total distance (km)
  - Total time (min / hours)
  - On-time delivery rate
  - Route efficiency (stops per km, utilisation)
"""
import pandas as pd
from typing import List, Dict
from config import CFG
from utils.logger import get_logger

log = get_logger("Evaluation")

def evaluate_routes(
    solutions: List[Dict],
    df: pd.DataFrame,
) -> Dict:
    """
    Compute and log comprehensive route metrics.
    """
    log.info("STEP 5: EVALUATION")

    total_distance = 0.0
    total_time = 0.0
    total_stops = 0
    on_time = 0
    late = 0
    route_details = []

    for sol in solutions:
        cluster_id = sol["cluster_id"]
        cust_data = sol["customer_data"]
        td = sol["total_distance_km"]
        tt = sol["total_time_min"]
        total_distance += td
        total_time += tt

        for route_idx, (route, times) in enumerate(
            zip(sol["routes"], sol["arrival_times"])
        ):
            stops = len(route) - 2   # exclude depot start and end node

            total_stops += stops

            route_dist = td / max(len(sol["routes"]), 1)
            route_time = tt / max(len(sol["routes"]), 1)

            # Check on-time status for each stop in this route
            route_on_time = 0
            route_late = 0
            for node, arr in zip(route, times):
                if node == 0:
                    continue
                cust_idx = node - 1
                if cust_idx < len(cust_data):
                    from step4_vrp_solver import parse_time_window
                    
                    tw_open, tw_close = parse_time_window(
                        cust_data[cust_idx].get("opening_hours")
                    )

                    if tw_open <= arr <= tw_close:
                        route_on_time += 1
                    else:
                        route_late += 1

            on_time += route_on_time
            late += route_late

            route_details.append({
                "cluster": cluster_id,
                "route": route_idx + 1,
                "stops": stops,
                "distance_km": round(route_dist, 2),
                "time_min": round(route_time, 1),
                "on_time": route_on_time,
                "late": route_late,
                "efficiency_stops_per_km": round(
                    stops / max(route_dist, 0.1), 2
                ),
            })

    # Compute summary metrics
    total_deliveries = on_time + late
    on_time_rate = (on_time / max(total_deliveries, 1)) * 100
    avg_dist_per_stop = total_distance / max(total_stops, 1)

    metrics = {
        "total_distance_km": round(total_distance, 2),
        "total_time_min": round(total_time, 1),
        "total_time_hours": round(total_time / 60, 2),
        "total_stops": total_stops,
        "total_routes": sum(len(s["routes"]) for s in solutions),
        "on_time_deliveries": on_time,
        "late_deliveries": late,
        "on_time_rate_pct": round(on_time_rate, 1),
        "avg_distance_per_stop_km": round(avg_dist_per_stop, 2),
        "route_details": route_details,
    }

    # summary table
    log.info("┌─────────────────────────────────────────────┐")
    log.info("│          ROUTE EVALUATION SUMMARY           │")
    log.info("├─────────────────────────────────────────────┤")
    log.info(f"│ Total Distance:     {metrics['total_distance_km']:>10.1f} km        │")
    log.info(f"│ Total Time:         {metrics['total_time_hours']:>10.1f} hours     │")
    log.info(f"│ Total Stops:        {metrics['total_stops']:>10d}            │")
    log.info(f"│ Total Routes:       {metrics['total_routes']:>10d}            │")
    log.info(f"│ On-Time Rate:       {metrics['on_time_rate_pct']:>10.1f}%          │")
    log.info(f"│ Avg Dist/Stop:      {metrics['avg_distance_per_stop_km']:>10.2f} km        │")
    log.info("└─────────────────────────────────────────────┘")

    # Log per-route breakdown at debug level
    for rd in route_details:
        log.debug(
            f"  Route {rd['cluster']}-{rd['route']}: "
            f"{rd['stops']} stops, {rd['distance_km']} km, "
            f"{rd['time_min']} min, OT={rd['on_time']}, Late={rd['late']}, "
            f"Eff={rd['efficiency_stops_per_km']} stops/km"
        )

    return metrics