"""
STEP 6: Output JSON + Interactive Map
  - Sequential numbering
  - Service time display
"""
import json
import os
import numpy as np
import folium
import pandas as pd
from typing import List, Dict
from config import CFG
from utils.logger import get_logger

log = get_logger("Output")

class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, np.bool_):
            return bool(obj)
        elif isinstance(obj, pd.Timestamp):
            return obj.isoformat()
        return super().default(obj)

COLORS = [
    "#e6194b", "#3cb44b", "#ffe119", "#4363d8", "#f58231",
    "#911eb4", "#42d4f4", "#f032e6", "#bfef45", "#fabed4",
    "#469990", "#dcbeff", "#9A6324", "#fffac8", "#800000",
    "#aaffc3", "#808000", "#ffd8b1", "#000075", "#a9a9a9",
]

def _clean_route_nodes(route_nodes, arrival_times, service_times_list):
    """Remove depot nodes that appear in the middle of a route."""
    if len(route_nodes) <= 2:
        return route_nodes, arrival_times, service_times_list

    cleaned_nodes = [route_nodes[0]]
    cleaned_times = [arrival_times[0]]
    cleaned_services = [service_times_list[0]]

    for i in range(1, len(route_nodes) - 1):
        if route_nodes[i] != 0:
            cleaned_nodes.append(route_nodes[i])
            cleaned_times.append(arrival_times[i])
            cleaned_services.append(service_times_list[i])

    cleaned_nodes.append(route_nodes[-1])
    cleaned_times.append(arrival_times[-1])
    cleaned_services.append(service_times_list[-1])

    return cleaned_nodes, cleaned_times, cleaned_services

def _format_time(minutes: int) -> str:
    """Convert minutes since midnight → HH:MM."""
    minutes = int(minutes)

    return f"{minutes // 60:02d}:{minutes % 60:02d}"

def generate_output_json(
    df: pd.DataFrame,
    solutions: List[Dict],
    metrics: Dict,
) -> str:
    output = {
        "metadata": {
            "generated_at": pd.Timestamp.now().isoformat(),
            "depot": {
                "lat": CFG.DEPOT_LAT,
                "lng": CFG.DEPOT_LNG,
                "address": CFG.DEPOT_ADDRESS,
            },
            "time_note": (
                "elapsed_arrival_min dan elapsed_departure_min adalah estimasi menit "
                "dari keberangkatan depot (T+0). Tambahkan ke jam mulai aktual di Android "
                "untuk mendapat jam estimasi nyata. Contoh: mulai 08:30, T+45 → tiba ~09:15."
            ),
            "metrics": metrics,
        },
        "routes": [],
    }

    for sol in solutions:
        sol_services = sol.get("service_times", None)
        sol_elapsed  = sol.get("elapsed_times", None)

        for route_idx, (raw_nodes, raw_times) in enumerate(
            zip(sol["routes"], sol["arrival_times"])
        ):
            if sol_services and route_idx < len(sol_services):
                raw_services = sol_services[route_idx]
            else:
                default_st = (CFG.SERVICE_TIME_MIN + CFG.SERVICE_TIME_MAX) // 2
                raw_services = [0 if n == 0 else default_st for n in raw_nodes]

            if sol_elapsed and route_idx < len(sol_elapsed):
                raw_elapsed = sol_elapsed[route_idx]
            else:
                depot_abs = raw_times[0] if raw_times else 0
                raw_elapsed = [t - depot_abs for t in raw_times]

            route_nodes, arrival_times, svc_times = _clean_route_nodes(
                raw_nodes, raw_times, raw_services
            )

            if len(raw_nodes) > 2:
                clean_elapsed = [raw_elapsed[0]]
                for i in range(1, len(raw_nodes) - 1):
                    if raw_nodes[i] != 0:
                        clean_elapsed.append(raw_elapsed[i])
                clean_elapsed.append(raw_elapsed[-1])
            else:
                clean_elapsed = raw_elapsed

            route_data = {
                "route_id": f"{sol['cluster_id']}_{route_idx + 1}",
                "stops": [],
            }

            customer_stop_num = 0

            for stop_i, (node, arr, svc) in enumerate(zip(route_nodes, arrival_times, svc_times)):
                elp = clean_elapsed[stop_i] if stop_i < len(clean_elapsed) else 0

                if node == 0:
                    route_data["stops"].append({
                        "type": "depot",
                        "order": 0,
                        "lat": float(CFG.DEPOT_LAT),
                        "lng": float(CFG.DEPOT_LNG),
                        "elapsed_arrival_min": 0,
                        "service_time_min": 0,
                        "elapsed_departure_min": 0,
                    })
                else:
                    customer_stop_num += 1
                    cust_idx = node - 1
                    cust = sol["customer_data"][cust_idx]

                    elapsed_departure = int(elp) + int(svc)

                    route_data["stops"].append({
                        "type": "customer",
                        "order": customer_stop_num,
                        "cleaned_name": cust.get("customer_cleaned", ""),
                        "original_name": cust.get("customer", ""),
                        "address": cust.get("address_cleaned", ""),
                        "lat": float(cust.get("lat", 0)),
                        "lng": float(cust.get("lng", 0)),
                        # Estimated times relative to depot departure
                        "elapsed_arrival_min": int(elp),
                        "service_time_min": int(svc),
                        "elapsed_departure_min": elapsed_departure,
                        # Debug log
                        "_ref_arrival_time": _format_time(arr),
                        "_ref_departure_time": _format_time(int(arr) + int(svc)),
                        # Metadata customer
                        "opening_hours": cust.get("opening_hours"),
                        "place_name": cust.get("place_name"),
                        "customer_initial": cust.get("customer_initial", ""),
                        "cluster": str(cust.get("cluster", "")),
                    })

            output["routes"].append(route_data)

    os.makedirs(os.path.dirname(CFG.OUTPUT_JSON) or ".", exist_ok=True)
    with open(CFG.OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2, cls=NumpyEncoder)

    log.info(f"[+] JSON written to {CFG.OUTPUT_JSON} ({len(output['routes'])} routes)")

    return CFG.OUTPUT_JSON

def generate_map(
    df: pd.DataFrame,
    solutions: List[Dict],
) -> str:
    log.info("[+] Generating interactive map...")

    all_lats = []
    all_lngs = []

    print(f"\n  - Depot: ({CFG.DEPOT_LAT}, {CFG.DEPOT_LNG})")

    # Collect all customer coordinates for map centering
    for sol in solutions:
        for cust in sol["customer_data"]:
            lat = cust.get("lat")
            lng = cust.get("lng")
            name = cust.get("customer_cleaned", "unknown")
            
            print(f"  - {name}: ({lat}, {lng})")
            
            if lat is not None and lng is not None:
                all_lats.append(float(lat))
                all_lngs.append(float(lng))

    # Warn if coordinates appear to be swapped
    if all_lats and all_lngs:
        avg_lat = sum(all_lats) / len(all_lats)
        avg_lng = sum(all_lngs) / len(all_lngs)
        
        print(f"\n[-] Average lat: {avg_lat}, Average lng: {avg_lng}")
        
        if abs(avg_lat) > 90:
            print("[!] WARNING: lat/lng might be SWAPPED!")

    # Center map on average coordinates or fall back to depot
    if all_lats and all_lngs:
        center_lat = sum(all_lats) / len(all_lats)
        center_lng = sum(all_lngs) / len(all_lngs)
    else:
        center_lat = CFG.DEPOT_LAT
        center_lng = CFG.DEPOT_LNG

    m = folium.Map(
        location=[center_lat, center_lng],
        zoom_start=12,
        tiles="cartodbpositron",
    )

    # Add depot marker
    folium.Marker(
        location=[CFG.DEPOT_LAT, CFG.DEPOT_LNG],
        popup=folium.Popup(
            f"<b>DEPOT</b><br>{CFG.DEPOT_ADDRESS}<br>"
            f"({CFG.DEPOT_LAT}, {CFG.DEPOT_LNG})",
            max_width=300,
        ),
        icon=folium.Icon(color="black", icon="home", prefix="fa"),
    ).add_to(m)

    # Draw each route as a feature group
    color_idx = 0
    for sol in solutions:
        sol_services = sol.get("service_times", None)

        for route_idx, (raw_nodes, raw_times) in enumerate(
            zip(sol["routes"], sol["arrival_times"])
        ):
            # Resolve service times, falling back to config default
            if sol_services and route_idx < len(sol_services):
                raw_services = sol_services[route_idx]
            else:
                default_st = (CFG.SERVICE_TIME_MIN + CFG.SERVICE_TIME_MAX) // 2
                raw_services = [0 if n == 0 else default_st for n in raw_nodes]

            route_nodes, arrival_times, svc_times = _clean_route_nodes(
                raw_nodes, raw_times, raw_services
            )

            color = COLORS[color_idx % len(COLORS)]
            color_idx += 1
            route_id = f"{sol['cluster_id']}_{route_idx + 1}"

            fg = folium.FeatureGroup(name=f"Route {route_id}")
            waypoints = []
            customer_stop_num = 0

            print(f"\n[+] Route {route_id}:")

            for node, arr, svc in zip(route_nodes, arrival_times, svc_times):
                if node == 0:
                    # Add depot as waypoint without a marker
                    waypoints.append([float(CFG.DEPOT_LAT), float(CFG.DEPOT_LNG)])
                    print(f"    #0 DEPOT")

                    continue

                customer_stop_num += 1

                cust_idx = node - 1
                cust = sol["customer_data"][cust_idx]
                lat = cust.get("lat")
                lng = cust.get("lng")

                # Skip stops with missing coordinates
                if lat is None or lng is None:
                    log.warning(
                        f"[!] Skipping stop with no coords: "
                        f"{cust.get('customer_cleaned')}"
                    )
                    customer_stop_num -= 1

                    continue

                lat = float(lat)
                lng = float(lng)
                waypoints.append([lat, lng])

                arrival_str = _format_time(arr)
                departure = int(arr) + int(svc)
                departure_str = _format_time(departure)

                # Print stop timeline to console
                print(
                    f"    #{customer_stop_num} {cust.get('customer_cleaned', '?')[:35]}"
                    f"  | Arrive: {arrival_str}"
                    f"  | Service: {int(svc)} min"
                    f"  | Depart: {departure_str}"
                )

                # Build popup with arrival, service, and departure info
                popup_html = f"""
                <div style="font-family: Arial; font-size: 12px; min-width: 220px;">
                    <div style="background: {color}; color: white; padding: 6px 10px;
                                border-radius: 4px 4px 0 0; font-weight: bold;">
                        Stop #{customer_stop_num} — Route {route_id}
                    </div>
                    <div style="padding: 8px 10px; border: 1px solid #ddd;
                                border-top: none; border-radius: 0 0 4px 4px;">
                        <b>{cust.get('customer_cleaned', 'N/A')}</b><br>
                        <span style="color: #666;">{cust.get('address_cleaned', '')}</span>
                        <hr style="margin: 6px 0; border-color: #eee;">
                        <table style="width: 100%; font-size: 11px;">
                            <tr>
                                <td>Arrival:</td>
                                <td style="text-align:right;"><b>{arrival_str}</b></td>
                            </tr>
                            <tr>
                                <td>Service:</td>
                                <td style="text-align:right;"><b>{int(svc)} menit</b></td>
                            </tr>
                            <tr>
                                <td>Departure:</td>
                                <td style="text-align:right;"><b>{departure_str}</b></td>
                            </tr>
                        </table>
                        <hr style="margin: 6px 0; border-color: #eee;">
                        <span style="font-size: 10px; color: #999;">
                            {cust.get('customer_initial', '')} |
                            ({lat:.4f}, {lng:.4f})
                        </span>
                    </div>
                </div>
                """

                folium.Marker(
                    location=[lat, lng],
                    popup=folium.Popup(popup_html, max_width=350),
                    icon=folium.DivIcon(
                        html=f"""
                        <div style="
                            background-color: {color};
                            color: white;
                            border-radius: 50%;
                            width: 28px;
                            height: 28px;
                            text-align: center;
                            line-height: 28px;
                            font-weight: bold;
                            font-size: 12px;
                            border: 2px solid white;
                            box-shadow: 0 0 3px rgba(0,0,0,0.4);
                        ">{customer_stop_num}</div>
                        """,
                        icon_size=(28, 28),
                        icon_anchor=(14, 14),
                    ),
                ).add_to(fg)

            print(f"[+] Total: {customer_stop_num} stops")

            # Draw route polyline if there are at least 2 waypoints
            if len(waypoints) > 1:
                folium.PolyLine(
                    waypoints,
                    color=color,
                    weight=4,
                    opacity=0.8,
                    dash_array="5 10" if route_idx % 2 else None,
                ).add_to(fg)

            fg.add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)

    # Fit map bounds to all customer locations
    if all_lats and all_lngs:
        m.fit_bounds([
            [min(all_lats), min(all_lngs)],
            [max(all_lats), max(all_lngs)],
        ])

    os.makedirs(os.path.dirname(CFG.OUTPUT_MAP_HTML) or ".", exist_ok=True)
    m.save(CFG.OUTPUT_MAP_HTML)

    log.info(f"[V] Map saved to {CFG.OUTPUT_MAP_HTML}")

    return CFG.OUTPUT_MAP_HTML