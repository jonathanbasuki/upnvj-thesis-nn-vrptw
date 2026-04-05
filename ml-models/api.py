"""
api.py — Full pipeline from raw CSV (no pre-geocoding required)
Run: uvicorn api:app --host 0.0.0.0 --port 8000 --reload
"""
import json
import os
import traceback
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Optional

from step1_cleaning import clean_pipeline
from step2_geocoding import Geocoder
from step3_clustering import cluster_customers
from step4_vrp_solver import solve_all_routes
from step5_evaluation import evaluate_routes
from step6_output import generate_output_json
from config import CFG

app = FastAPI(title="VRP Route Optimizer", version="3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# CONFIG
# Path to your raw customer CSV
# Columns required: cluster, customer, customer_initial, address
RAW_CSV_PATH = os.path.join("data", "DATASET_CUSTOMER.csv")

# HELPERS
def _load_raw_csv() -> pd.DataFrame:
    """Load raw customer CSV. Validates required columns."""
    if not os.path.exists(RAW_CSV_PATH):
        raise HTTPException(
            status_code=404,
            detail=f"Customer file not found at '{RAW_CSV_PATH}'. "
                   f"Place your CSV there with columns: "
                   f"cluster, customer, customer_initial, address"
        )

    df = pd.read_csv(RAW_CSV_PATH, dtype=str).fillna("")

    required = {"cluster", "customer", "customer_initial", "address"}
    missing  = required - set(df.columns)
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"CSV missing columns: {list(missing)}. "
                   f"Required: cluster, customer, customer_initial, address"
        )

    return df

# REQUEST MODELS
class SolveSelectedRequest(BaseModel):
    customer_ids: List[str]   # list of customer_initial values e.g. ["B11","D01"]

# ENDPOINTS
@app.get("/health")
def health():
    return {"status": "ok", "version": "3.0"}

@app.get("/customers")
def get_customers(
    cluster: Optional[str] = None,
    search:  Optional[str] = None,
    limit:   int = 1000,
):
    """
    Return all customers from raw CSV for the Android picker.
    No geocoding — just loads name, address, cluster, customer_initial.
    Supports optional cluster filter and name/address search.
    """
    try:
        df = _load_raw_csv()

        # Optional: run step1 cleaning on the raw names so the app
        # shows "APOTEK SARI" instead of "SARI APT"
        # This is fast (no API calls) so it's safe to do on every request
        try:
            df = clean_pipeline(df)
            name_col = "customer_cleaned"
        except Exception:
            # If cleaning fails for any reason, fall back to raw name
            name_col = "customer"

        # Filter by cluster
        if cluster:
            df = df[df["cluster"].str.upper() == cluster.upper()]

        # Filter by search query
        if search:
            s = search.lower()
            df = df[
                df[name_col].str.lower().str.contains(s, na=False) |
                df["address"].str.lower().str.contains(s, na=False)   |
                df["customer_initial"].str.lower().str.contains(s, na=False)
            ]

        df = df.head(limit).reset_index(drop=True)

        # Build clusters list for filter chips (from full dataset)
        all_df   = _load_raw_csv()
        clusters = sorted(all_df["cluster"].dropna().str.strip().unique().tolist())

        customers = []
        for _, row in df.iterrows():
            customers.append({
                "id":               str(row.get("customer_initial", "")).strip(),
                "customer_initial": str(row.get("customer_initial", "")).strip(),
                "cluster":          str(row.get("cluster", "")).strip(),
                "customer_cleaned": str(row.get(name_col, "")).strip(),
                "original_name":    str(row.get("customer", "")).strip(),
                "address":          str(row.get("address", "")).strip(),
                "lat":              None,
                "lng":              None,
                "open_time":        "",
                "close_time":       "",
            })

        return {
            "total":     len(customers),
            "clusters":  clusters,
            "customers": customers,
        }

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/route/solve-selected")
def solve_selected(req: SolveSelectedRequest):
    if not req.customer_ids:
        raise HTTPException(status_code=400, detail="No customers selected.")
    if len(req.customer_ids) < 2:
        raise HTTPException(status_code=400, detail="Select at least 2 customers.")

    try:
        # 1. Load & filter
        df_raw   = _load_raw_csv()
        selected = df_raw[
            df_raw["customer_initial"].str.strip().isin(req.customer_ids)
        ].copy().reset_index(drop=True)

        not_found = set(req.customer_ids) - set(selected["customer_initial"].str.strip())
        if not_found:
            raise HTTPException(
                status_code=400,
                detail=f"IDs not found: {sorted(not_found)}"
            )

        # 2. Step 1: Clean
        df_clean = clean_pipeline(selected)

        # 3. Step 2: Geocode
        geocoder = Geocoder()
        df_geo   = geocoder.geocode_dataframe(df_clean)
        df_geo   = geocoder.validate_coordinates(df_geo)

        ok_count = (df_geo["geocode_status"] == "OK").sum()
        if ok_count < 2:
            raise HTTPException(
                status_code=422,
                detail=f"Only {ok_count} location(s) geocoded. Need at least 2."
            )

        failed = df_geo[df_geo["geocode_status"] != "OK"]["customer_cleaned"].tolist()
        df_geo = df_geo[df_geo["geocode_status"] == "OK"].reset_index(drop=True)

        # 4. Step 3: Cluster
        df_cluster = cluster_customers(df_geo)

        # 5. Step 4: VRP
        solutions, df_routed = solve_all_routes(df_cluster, gmaps_client=None)
        if not solutions:
            raise HTTPException(status_code=422, detail="VRP solver found no solution.")

        # 6. Step 5 + 6: Evaluate + JSON only 
        metrics = evaluate_routes(solutions, df_routed)

        # Call generate_output_json directly
        output_path = generate_output_json(df_routed, solutions, metrics)

        # Read and return immediately
        with open(output_path, "r", encoding="utf-8") as f:
            result = json.load(f)

        if failed:
            result["_summary"] = {
                "geocode_failed": failed,
                "message": f"{len(failed)} location(s) skipped (geocode failed)"
            }

        return JSONResponse(content=result)

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Pipeline error: {str(e)}")