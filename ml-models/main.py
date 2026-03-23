"""
MAIN: Full VRP Pipeline Orchestrator
Step 1 → Clean
Step 2 → Geocode
Step 2B → Export Geocoded Data (lat, lng, open hours) to new file
Step 3 → Cluster
Step 4 → VRP Solve
Step 5 → Evaluate
Step 6 → Output JSON + Map
Step 8 → Traffic (integrated into Step 4)

Run:
!pip install -r requirements.txt
! python main.py OR %run main.py

Environment:
All config loaded from .env file
See .env.example for template
"""
import os
import sys
import signal
import pandas as pd
from config import CFG
from utils.logger import get_logger

log = get_logger("Main")

# TIMEOUT HANDLER for hanging API calls
class TimeoutError(Exception):
    pass

def _timeout_handler(signum, frame):
    raise TimeoutError("Operation timed out")

def _validate_api_key(api_key: str, timeout_sec: int = 10):
    """
    Validate Google Maps API key with timeout.
    Return: (gmaps_client, api_available)
    """
    log.info("Validating Google Maps API key...")
    if not api_key or api_key == "YOUR_API_KEY_HERE":
        log.warning("[X] GOOGLE_API_KEY not set in .env — running offline")
        
        return None, False
    try:
        import googlemaps
    except ImportError:
        log.error("[X] googlemaps not installed. Run: pip install googlemaps")
        
        return None, False
    try:
        log.info(f"[+] Creating googlemaps client (timeout={timeout_sec}s)...")
        client = googlemaps.Client(
            key=api_key,
            timeout=timeout_sec,    # enforce HTTP request timeout
        )
        log.info("[+] Client created. Testing geocode...")

        # Lightweight test call to verify the key works
        result = client.geocode("Jakarta", language="id")

        if result:
            log.info(f"[V] API validated: {result[0].get('formatted_address', 'OK')}")
            
            return client, True
        else:
            log.warning("[X] API returned empty result")
            
            return None, False
    except Exception as e:
        log.warning(f"[X] API validation failed: {type(e).__name__}: {e}")
        
        return None, False

# LAZY IMPORTS — only load step modules when needed
def _import_steps():
    """Import all step modules. Raises with a clear message if any fail."""
    modules = {}
    required = [
        ("step1_cleaning", "clean_pipeline"),
        ("step2_geocoding", "Geocoder"),
        ("step2b_export_geocode", "export_geocoded_data"),
        ("step3_clustering", "cluster_customers"),
        ("step4_vrp_solver", "solve_all_routes"),
        ("step5_evaluation", "evaluate_routes"),
        ("step6_output", "generate_output_json"),
        ("step6_output", "generate_map"),
    ]

    for module_name, func_name in required:
        try:
            mod = __import__(module_name)
            func = getattr(mod, func_name)
            modules[func_name] = func
            log.debug(f"[-] {module_name}.{func_name}")
        except ImportError as e:
            log.error(f"[X] Cannot import {module_name}: {e}")
            log.error(f"    Check if {module_name}.py exists")

            raise
        except AttributeError as e:
            log.error(f"[X] {module_name} has no '{func_name}': {e}")

            raise

    return modules

# LOAD DATA
def load_data(filepath: str = None) -> pd.DataFrame:
    """Load raw CSV from path specified in .env → INPUT_CSV."""
    if filepath is None:
        filepath = CFG.INPUT_CSV

    log.info(f"[-] Loading data from: {filepath}")
    
    if not os.path.exists(filepath):
        log.error(f"[!] Data file not found: {filepath}")
        log.info("[-] Creating demo dataset...")
        
        demo_data = {
            "cluster": ["B", "B", "B", "A", "A", "A", "C", "C"],
            "customer": [
                "AMANAH_JAKARTA BARAT TO / SARI BERKAH APT",
                "SEHAT SELALU APT",
                "MUTIARA_PALMERAH TO",
                "KIMIA FARMA APT",
                "BINTANG HUSADA RS",
                "CITRA_DEPOK KL",
                "MAJU JAYA_TANGERANG TO",
                "SENTOSA_BEKASI APT / PRIMA MEDIKA KL",
            ],
            "customer_initial": [
                "B01", "B02", "B03", "A01", "A02", "A03", "C01", "C02"
            ],
            "address": [
                "JL. ANGGREK GARUDA RT.04/RW.02 KEMANGGISAN, KEC. PALMERAH",
                "JL. PANJANG NO.12 KEB0N JERUK, JAKARTA BARAT",
                "JL. PALMERAH BARAT NO.5, KEC. PALMERAH, JAKARTA BARAT",
                "JL. MARGONDA RAYA NO.100, DEPOK",
                "JL. RAYA BOGOR KM.30, JAKARTA TIMUR",
                "JL. SAWANGAN RAYA NO.15, KEC. SAWANGAN, DEPOK",
                "JL. MH THAMRIN NO.22, TANGERANG",
                "JL. JEND. SUDIRMAN NO.88, BEKASI",
            ],
        }
        
        df = pd.DataFrame(demo_data)
        os.makedirs(os.path.dirname(filepath) or "data", exist_ok=True)
        df.to_csv(filepath, index=False)
        log.info(f"[V] Demo data saved to {filepath}")
        
        return df
    
    df = pd.read_csv(filepath)
    log.info(f"[V] Loaded {len(df)} rows from {filepath}")
    
    return df

# MAIN PIPELINE
def main():
    """Execute the full pipeline."""
    log.info("PRODUCTION VRP PIPELINE — STARTING")
    # Print loaded config from .env
    CFG.print_config()
    # Import all step modules before running anything
    log.info("[+] Loading pipeline modules...")
    
    try:
        steps = _import_steps()
    except Exception as e:
        log.error(f"[X] Failed to import modules: {e}")

        return None, None, None
    
    clean_pipeline       = steps["clean_pipeline"]
    Geocoder             = steps["Geocoder"]
    export_geocoded_data = steps["export_geocoded_data"]
    cluster_customers    = steps["cluster_customers"]
    solve_all_routes     = steps["solve_all_routes"]
    evaluate_routes      = steps["evaluate_routes"]
    generate_output_json = steps["generate_output_json"]
    generate_map         = steps["generate_map"]
    
    log.info("[V] All modules loaded")

    # Validate API key before starting any step
    gmaps_client, api_available = _validate_api_key(
        CFG.GOOGLE_API_KEY,
        timeout_sec=10,
    )
    log.info(f"[V] API available: {api_available}")

    # Step 1: Data Cleaning
    log.info(">>> STEP 1: Data Cleaning")
    raw_df = load_data()
    cleaned_df = clean_pipeline(raw_df)
    log.info(f"<<< STEP 1 done: {len(cleaned_df)} rows")

    # Step 2: Geocoding
    log.info(">>> STEP 2: Geocoding")

    if api_available:
        geocoder = Geocoder()
        geo_df = geocoder.geocode_dataframe(cleaned_df)
        geo_df = Geocoder.validate_coordinates(geo_df)
    else:
        log.warning("[!] Skipping real geocoding — assigning synthetic coordinates")
        geo_df = _assign_synthetic_coords(cleaned_df)

    log.info(f"<<< STEP 2 done: {len(geo_df)} rows")

    # Step 2B: Export Geocoded Data
    log.info(">>> STEP 2B: Export Geocoded Data")

    try:
        export_files = export_geocoded_data(
            df=geo_df,
            formats=["csv", "json", "xlsx"],
            output_dir=os.path.dirname(CFG.OUTPUT_JSON) or "data",
        )
        log.info(f"<<< STEP 2B done: {export_files}")
    except Exception as e:
        log.warning(f"[!] Step 2B export failed (non-critical): {e}")
        export_files = {}

    # Drop rows without valid coordinates before clustering
    before = len(geo_df)
    geo_df = geo_df.dropna(subset=["lat", "lng"]).reset_index(drop=True)
    log.info(f"[V] Rows with valid coordinates: {len(geo_df)} / {before}")
    
    if len(geo_df) == 0:
        log.error("[X] No valid coordinates found. Pipeline aborted.")
        
        return None, None, None
    
    # Step 3: Clustering
    log.info(">>> STEP 3: Clustering")
    clustered_df = cluster_customers(geo_df)
    log.info(f"<<< STEP 3 done: {clustered_df['route_cluster'].nunique()} clusters")
    
    # Step 4: VRP Solver
    log.info(">>> STEP 4: VRP Solver")
    solutions, routed_df = solve_all_routes(clustered_df, gmaps_client)
    log.info(f"<<< STEP 4 done: {len(solutions)} solutions")
    
    if not solutions:
        log.error("[X] VRP solver returned no solutions. Pipeline aborted.")

        return routed_df, [], {}

    # Step 5: Evaluation
    log.info(">>> STEP 5: Evaluation")
    metrics = evaluate_routes(solutions, routed_df)
    log.info("<<< STEP 5 done")
    
    # Step 6: Output JSON + Map
    log.info(">>> STEP 6: Output JSON + Map")
    json_path = generate_output_json(routed_df, solutions, metrics)
    map_path = generate_map(routed_df, solutions)
    log.info("<<< STEP 6 done")
    
    # Final summary
    log.info("[V] PIPELINE COMPLETE")
    log.info("    [+] GEOCODED DATA (Step 2B):")
    log.info(f"        CSV:   {export_files.get('csv', 'N/A')}")
    log.info(f"        JSON:  {export_files.get('json', 'N/A')}")
    log.info(f"        XLSX:  {export_files.get('xlsx', 'N/A')}")
    log.info("    [+] VRP RESULTS (Step 4-6):")
    log.info(f"        Routes JSON: {json_path}")
    log.info(f"        Routes Map:  {map_path}")
    log.info("    [+] KEY METRICS:")
    log.info(f"        Distance:  {metrics.get('total_distance_km', 'N/A')} km")
    log.info(f"        Time:      {metrics.get('total_time_hours', 'N/A')} hours")
    log.info(f"        Routes:    {metrics.get('total_routes', 'N/A')}")
    log.info(f"        Stops:     {metrics.get('total_stops', 'N/A')}")
    log.info(f"        On-Time:   {metrics.get('on_time_rate_pct', 'N/A')}%")
    
    return routed_df, solutions, metrics

def _assign_synthetic_coords(df: pd.DataFrame) -> pd.DataFrame:
    """For demo/offline mode: scatter points around depot location."""
    import numpy as np
    
    np.random.seed(42)

    n = len(df)
    df = df.copy()

    df["lat"] = CFG.DEPOT_LAT + np.random.uniform(-0.15, 0.15, n)
    df["lng"] = CFG.DEPOT_LNG + np.random.uniform(-0.15, 0.15, n)
    df["formatted_address"] = df.get("address_cleaned", df.get("address", ""))
    df["place_name"] = None
    df["opening_hours"] = None
    df["geocode_status"] = "SYNTHETIC"
    df["coord_valid"] = True

    return df

# Google Colab convenience wrapper
def run_in_colab(csv_url: str = None, api_key: str = None):
    """
    Usage in Colab:
    from main import run_in_colab
    df, solutions, metrics = run_in_colab(
        csv_url="https://drive.google.com/...",
        api_key="AIza..."
    )
    """
    if api_key:
        os.environ["GOOGLE_API_KEY"] = api_key
        CFG.GOOGLE_API_KEY = api_key

    if csv_url:
        import urllib.request

        os.makedirs(
            os.path.dirname(CFG.INPUT_CSV) or "data",
            exist_ok=True,
        )
        urllib.request.urlretrieve(csv_url, CFG.INPUT_CSV)
        log.info(f"[V] Downloaded CSV → {CFG.INPUT_CSV}")

    return main()

if __name__ == "__main__":
    main()