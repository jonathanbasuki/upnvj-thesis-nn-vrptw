"""
MAIN: NN VRPTW Pipeline Orchestrator
  Step 1  → Clean
  Step 2  → Geocode
  Step 2B → Export Geocoded Data (lat, lng, open hours) ke file baru
  Step 3  → Cluster
  Step 4  → VRP Solve
  Step 5  → Evaluate
  Step 6  → Output JSON + Map
  Step 8  → Traffic (integrated into Step 4)

Run:
  !pip install -r requirements.txt
  python{YOUR_PYTHON_VER} main.py OR %run main.py

Environment:
  All config loaded from .env file
  See .env.example for template
"""
import os
import sys
import pandas as pd
import googlemaps
from config import CFG
from utils.logger import get_logger
from step1_cleaning import clean_pipeline
from step2_geocoding import Geocoder
from step2b_export_geocode import export_geocoded_data
from step3_clustering import cluster_customers
from step4_vrp_solver import solve_all_routes
from step5_evaluation import evaluate_routes
from step6_output import generate_output_json, generate_map

log = get_logger("Main")

def load_data(filepath: str = None) -> pd.DataFrame:
    """Load raw CSV from path specified in .env → INPUT_CSV."""
    if filepath is None:
        filepath = CFG.INPUT_CSV

    if not os.path.exists(filepath):
        log.error(f"Data file not found: {filepath}.")
        log.info("Creating demo dataset...")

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

        log.info(f"V - Demo data saved to {filepath}!")
        
        return df

    df = pd.read_csv(filepath)
    log.info(f"V - Loaded {len(df)} rows from {filepath}!")
    
    return df

def main():
    """Execute the full pipeline."""
    log.info("=" * 60)
    log.info("   PRODUCTION - STARTING PIPELINE")
    log.info("=" * 60)

    # Print loaded config from .env 
    CFG.print_config()

    # Validate API key
    gmaps_client = None
    api_available = False

    if CFG.GOOGLE_API_KEY and CFG.GOOGLE_API_KEY != "YOUR_API_KEY_HERE":
        try:
            gmaps_client = googlemaps.Client(key=CFG.GOOGLE_API_KEY)
            
            # Validate API key
            gmaps_client.geocode("Jakarta", language="id")
            api_available = True

            log.info("V - Google Maps API key validated!")
        except Exception as e:
            log.warning(f"X - Google Maps API unavailable: {e}")
            log.warning("    Using haversine fallback.")
    else:
        log.warning("X - GOOGLE_API_KEY not set in .env.")

    # Step 1: Data Cleaning 
    # Uses: CFG.FUZZY_DEDUP_THRESHOLD, CFG.ABBREVIATION_MAP,
    #       CFG.ADDRESS_NORMALIZATION
    raw_df = load_data()
    cleaned_df = clean_pipeline(raw_df)

    # Step 2: Geocoding 
    # Uses: CFG.GOOGLE_API_KEY, CFG.GEOCODE_CACHE_FILE,
    #       CFG.GEOCODE_MAX_RETRIES, CFG.GEOCODE_RETRY_DELAY,
    #       CFG.GEOCODE_COUNTRY, CFG.GEOCODE_BIAS_REGIONS
    if api_available:
        geocoder = Geocoder()
        geo_df = geocoder.geocode_dataframe(cleaned_df)
        geo_df = Geocoder.validate_coordinates(geo_df)
    else:
        log.warning("X - Skipping real geocoding.")
        geo_df = _assign_synthetic_coords(cleaned_df)

    # Step 2B: Export Geocoded Data 
    # Uses: CFG.DEFAULT_OPEN, CFG.DEFAULT_CLOSE
    export_files = export_geocoded_data(
        df=geo_df,
        formats=["csv", "json", "xlsx"],
        output_dir=os.path.dirname(CFG.OUTPUT_JSON) or "data",
    )
    log.info(f"V - Geocoded export files: {export_files}!")

    # Drop rows without coordinates
    before = len(geo_df)
    geo_df = geo_df.dropna(subset=["lat", "lng"]).reset_index(drop=True)
    log.info(f"    Rows with valid coordinates: {len(geo_df)} / {before}!")

    # Step 3: Clustering 
    # Uses: CFG.CLUSTER_SEED_METHOD, CFG.MAX_STOPS_PER_ROUTE,
    #       CFG.MAX_ROUTE_DISTANCE_KM, CFG.DEPOT_LAT, CFG.DEPOT_LNG
    clustered_df = cluster_customers(geo_df)

    # Step 4: VRP 
    # Uses: CFG.DEPOT_LAT, CFG.DEPOT_LNG, CFG.DEPOT_OPEN, CFG.DEPOT_CLOSE,
    #       CFG.DEFAULT_OPEN, CFG.DEFAULT_CLOSE,
    #       CFG.SERVICE_TIME_MIN, CFG.SERVICE_TIME_MAX,
    #       CFG.MAX_STOPS_PER_ROUTE, CFG.MAX_ROUTE_DISTANCE_KM,
    #       CFG.MAX_SOLVER_TIME_SEC, CFG.SPEED_KMH_FALLBACK,
    #       CFG.USE_LIVE_TRAFFIC, CFG.USE_MULTI_SLOT_TRAFFIC
    solutions, routed_df = solve_all_routes(clustered_df, gmaps_client)

    # Step 5: Evaluation 
    metrics = evaluate_routes(solutions, routed_df)

    # Step 6: Output 
    # Uses: CFG.OUTPUT_JSON, CFG.OUTPUT_MAP_HTML,
    #       CFG.DEPOT_LAT, CFG.DEPOT_LNG, CFG.DEPOT_ADDRESS,
    #       CFG.SERVICE_TIME_MIN, CFG.SERVICE_TIME_MAX
    json_path = generate_output_json(routed_df, solutions, metrics)
    map_path = generate_map(routed_df, solutions)

    # Summary 
    log.info("=" * 60)
    log.info("   PIPELINE COMPLETED SUCCESSFULLY!")
    log.info("─" * 60)
    log.info("   + GEOCODED DATA (Step 2B):")
    log.info(f"      CSV:   {export_files.get('csv', 'N/A')}")
    log.info(f"      JSON:  {export_files.get('json', 'N/A')}")
    log.info(f"      XLSX:  {export_files.get('xlsx', 'N/A')}")
    log.info("   + VRP RESULTS (Step 4-6):")
    log.info(f"      Routes JSON: {json_path}")
    log.info(f"      Routes Map:  {map_path}")
    log.info("─" * 60)
    log.info("   + KEY METRICS:")
    log.info(f"      Total Distance:  {metrics.get('total_distance_km', 'N/A')} km")
    log.info(f"      Total Time:      {metrics.get('total_time_hours', 'N/A')} hours")
    log.info(f"      Total Routes:    {metrics.get('total_routes', 'N/A')}")
    log.info(f"      Total Stops:     {metrics.get('total_stops', 'N/A')}")
    log.info(f"      On-Time Rate:    {metrics.get('on_time_rate_pct', 'N/A')}%")
    log.info("─" * 60)
    log.info("   +  CONFIG (from .env):")
    log.info(f"      Depot:           ({CFG.DEPOT_LAT}, {CFG.DEPOT_LNG})")
    log.info(f"      Depot Hours:     {CFG.DEPOT_OPEN} - {CFG.DEPOT_CLOSE}")
    log.info(f"      Customer Hours:  {CFG.DEFAULT_OPEN} - {CFG.DEFAULT_CLOSE}")
    log.info(f"      Service Time:    {CFG.SERVICE_TIME_MIN}-{CFG.SERVICE_TIME_MAX} min")
    log.info(f"      Live Traffic:    {CFG.USE_LIVE_TRAFFIC}")
    log.info(f"      Multi-Slot:      {CFG.USE_MULTI_SLOT_TRAFFIC}")
    log.info("=" * 60)

    return routed_df, solutions, metrics

def _assign_synthetic_coords(df: pd.DataFrame) -> pd.DataFrame:
    """
    For demo/offline mode: scatter points around depot location
    defined in .env (DEPOT_LAT, DEPOT_LNG).
    """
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

#  Google Colab
def run_in_colab(csv_url: str = None, api_key: str = None):
    """
    Convenience wrapper for Google Colab.
    
    Option 1 — Pass directly:
        from main import run_in_colab
        df, solutions, metrics = run_in_colab(
            csv_url="https://drive.google.com/...",
            api_key="AIza..."
        )
    
    Option 2 — Use Colab Secrets:
        from google.colab import userdata
        import os
        os.environ["GOOGLE_API_KEY"] = userdata.get("GOOGLE_API_KEY")
        
        from main import main
        df, solutions, metrics = main()
    
    Option 3 — Create .env in Colab:
        %%writefile .env
        GOOGLE_API_KEY=AIzaSy...
        DEPOT_LAT=-6.2088
        ...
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
        log.info(f"Downloaded CSV from {csv_url} → {CFG.INPUT_CSV}!")

    return main()

if __name__ == "__main__":
    main()