"""
Central configuration — loads ALL values from .env file.

Usage:
    from config import CFG
    print(CFG.GOOGLE_API_KEY)
    print(CFG.DEPOT_LAT)
"""
import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict

#  Load .env file
try:
    from dotenv import load_dotenv

    _env_path = Path(__file__).resolve().parent / ".env"
    _loaded = load_dotenv(_env_path)

    if _loaded:
        print(f"[V] .env loaded from: {_env_path}")
    else:
        _loaded = load_dotenv()

        if _loaded:
            print("[V] .env loaded from current directory!")
        else:
            print("[X] .env file not found!")
except ImportError:
    print("[X] python-dotenv not installed. Run: pip install python-dotenv")

#  Helper functions: safe type conversion from env strings
def _env(key: str, default: str = "") -> str:
    """Get string from environment."""
    return os.getenv(key, default)

def _env_float(key: str, default: float = 0.0) -> float:
    """Get float from environment."""
    val = os.getenv(key)

    if val is None or val.strip() == "":
        return default
    try:
        return float(val)
    except ValueError:
        print(f"[X] Invalid float for {key}={val}, using default={default}")
        return default

def _env_int(key: str, default: int = 0) -> int:
    """Get int from environment."""
    val = os.getenv(key)
    
    if val is None or val.strip() == "":
        return default
    try:
        return int(val)
    except ValueError:
        print(f"[X] Invalid int for {key}={val}, using default={default}")
        return default

def _env_bool(key: str, default: bool = False) -> bool:
    """Get bool from environment. Accepts: true/false/1/0/yes/no."""
    val = os.getenv(key)

    if val is None or val.strip() == "":
        return default
    return val.lower().strip() in ("true", "1", "yes", "on")

def _env_list(key: str, default: List[str] = None) -> List[str]:
    """Get comma-separated list from environment."""
    val = os.getenv(key)

    if val is None or val.strip() == "":
        return default or []
    
    return [item.strip() for item in val.split(",") if item.strip()]

#  CONFIG DATACLASS
@dataclass
class Config:
    # Google API
    GOOGLE_API_KEY: str = field(
        default_factory=lambda: _env("GOOGLE_API_KEY")
    )

    # Depot
    DEPOT_LAT: float = field(
        default_factory=lambda: _env_float("DEPOT_LAT")
    )
    DEPOT_LNG: float = field(
        default_factory=lambda: _env_float("DEPOT_LNG")
    )
    DEPOT_ADDRESS: str = field(
        default_factory=lambda: _env("DEPOT_ADDRESS")
    )
    DEPOT_OPEN: str = field(
        default_factory=lambda: _env("DEPOT_OPEN")
    )
    DEPOT_CLOSE: str = field(
        default_factory=lambda: _env("DEPOT_CLOSE")
    )

    # Geocoding
    GEOCODE_BIAS_REGIONS: List[str] = field(
        default_factory=lambda: _env_list(
            "GEOCODE_BIAS_REGIONS"
        )
    )
    GEOCODE_COUNTRY: str = field(
        default_factory=lambda: _env("GEOCODE_COUNTRY")
    )
    GEOCODE_CACHE_FILE: str = field(
        default_factory=lambda: _env("GEOCODE_CACHE_FILE")
    )
    GEOCODE_MAX_RETRIES: int = field(
        default_factory=lambda: _env_int("GEOCODE_MAX_RETRIES")
    )
    GEOCODE_RETRY_DELAY: float = field(
        default_factory=lambda: _env_float("GEOCODE_RETRY_DELAY")
    )

    # Cleaning
    FUZZY_DEDUP_THRESHOLD: int = field(
        default_factory=lambda: _env_int("FUZZY_DEDUP_THRESHOLD")
    )

    # Abbreviation & address maps
    ABBREVIATION_MAP: Dict[str, str] = field(default_factory=lambda: {
        r'\bAPT\b':  'APOTEK',
        r'\bTO\b':   'TOKO OBAT',
        r'\bRS\b':   'RUMAH SAKIT',
        r'\bPBF\b':  'PEDAGANG BESAR FARMASI',
        r'\bKL\b':   'KLINIK',
    })
    ADDRESS_NORMALIZATION: Dict[str, str] = field(default_factory=lambda: {
        r'\bJL\.?\b':       'JALAN',
        r'\bKEC\.?\b':      'KECAMATAN',
        r'\bKEL\.?\b':      'KELURAHAN',
        r'\bRT\.?\b':       'RT',
        r'\bRW\.?\b':       'RW',
        r'\bGG\.?\b':       'GANG',
        r'\bKEB0N\b':       'KEBON',
        r'\bJKT\b':         'JAKARTA',
        r'\bTNG\b':         'TANGERANG',
        r'\bBKS\b':         'BEKASI',
        r'\bDPK\b':         'DEPOK',
    })

    # Clustering
    MAX_STOPS_PER_ROUTE: int = field(
        default_factory=lambda: _env_int("MAX_STOPS_PER_ROUTE")
    )
    MAX_ROUTE_DISTANCE_KM: float = field(
        default_factory=lambda: _env_float("MAX_ROUTE_DISTANCE_KM")
    )
    CLUSTER_SEED_METHOD: str = field(
        default_factory=lambda: _env("CLUSTER_SEED_METHOD")
    )

    # VRP
    SERVICE_TIME_MIN: int = field(
        default_factory=lambda: _env_int("SERVICE_TIME_MIN")
    )
    SERVICE_TIME_MAX: int = field(
        default_factory=lambda: _env_int("SERVICE_TIME_MAX")
    )
    DEFAULT_OPEN: str = field(
        default_factory=lambda: _env("DEFAULT_OPEN")
    )
    DEFAULT_CLOSE: str = field(
        default_factory=lambda: _env("DEFAULT_CLOSE")
    )
    VEHICLE_COUNT: int = field(
        default_factory=lambda: _env_int("VEHICLE_COUNT")
    )
    VEHICLE_CAPACITY: int = field(
        default_factory=lambda: _env_int("VEHICLE_CAPACITY")
    )
    MAX_SOLVER_TIME_SEC: int = field(
        default_factory=lambda: _env_int("MAX_SOLVER_TIME_SEC")
    )
    SPEED_KMH_FALLBACK: float = field(
        default_factory=lambda: _env_float("SPEED_KMH_FALLBACK")
    )

    # Traffic
    USE_LIVE_TRAFFIC: bool = field(
        default_factory=lambda: _env_bool("USE_LIVE_TRAFFIC")
    )
    USE_MULTI_SLOT_TRAFFIC: bool = field(
        default_factory=lambda: _env_bool("USE_MULTI_SLOT_TRAFFIC")
    )

    # Output
    OUTPUT_JSON: str = field(
        default_factory=lambda: _env("OUTPUT_JSON")
    )
    OUTPUT_MAP_HTML: str = field(
        default_factory=lambda: _env("OUTPUT_MAP_HTML")
    )
    INPUT_CSV: str = field(
        default_factory=lambda: _env("INPUT_CSV")
    )

    # Debug
    DEBUG: bool = field(
        default_factory=lambda: _env_bool("DEBUG")
    )

    # Post-init validation
    def __post_init__(self):
        """Validate critical config values after loading."""
        errors = []

        if not self.GOOGLE_API_KEY or self.GOOGLE_API_KEY == "YOUR_API_KEY_HERE":
            print("X - GOOGLE_API_KEY not set")

        if not (-90 <= self.DEPOT_LAT <= 90):
            errors.append(f"DEPOT_LAT={self.DEPOT_LAT} out of range [-90, 90]")

        if not (-180 <= self.DEPOT_LNG <= 180):
            errors.append(f"DEPOT_LNG={self.DEPOT_LNG} out of range [-180, 180]")

        if self.SERVICE_TIME_MIN > self.SERVICE_TIME_MAX:
            errors.append(
                f"SERVICE_TIME_MIN ({self.SERVICE_TIME_MIN}) > "
                f"SERVICE_TIME_MAX ({self.SERVICE_TIME_MAX})"
            )

        if self.MAX_STOPS_PER_ROUTE < 1:
            errors.append("MAX_STOPS_PER_ROUTE must be >= 1")

        # Validate time format HH:MM
        for field_name in ["DEPOT_OPEN", "DEPOT_CLOSE", "DEFAULT_OPEN", "DEFAULT_CLOSE"]:
            val = getattr(self, field_name)

            try:
                h, m = val.split(":")
                int(h)
                int(m)
            except (ValueError, AttributeError):
                errors.append(f"{field_name}='{val}' — invalid format, expected HH:MM")

        if errors:
            print("[X] CONFIG VALIDATION ERRORS:")

            for e in errors:
                print(f"   • {e}")

    def print_config(self):
        """Print current configuration (mask API key)."""
        if self.GOOGLE_API_KEY and len(self.GOOGLE_API_KEY) > 12:
            masked_key = self.GOOGLE_API_KEY[:8] + "..." + self.GOOGLE_API_KEY[-4:]
        else:
            masked_key = "****"

        print("\n┌─────────────────────────────────────────────────┐")
        print("│           CURRENT CONFIGURATION                 │")
        print("├─────────────────────────────────────────────────┤")
        print(f"│ API Key:          {masked_key:<30s}│")
        print(f"│ Depot:            ({self.DEPOT_LAT}, {self.DEPOT_LNG})")
        print(f"│ Depot Address:    {self.DEPOT_ADDRESS[:40]}")
        print(f"│ Depot Hours:      {self.DEPOT_OPEN} - {self.DEPOT_CLOSE}")
        print(f"│ Customer Hours:   {self.DEFAULT_OPEN} - {self.DEFAULT_CLOSE}")
        print(f"│ Service Time:     {self.SERVICE_TIME_MIN}-{self.SERVICE_TIME_MAX} min")
        print(f"│ Max Stops/Route:  {self.MAX_STOPS_PER_ROUTE}")
        print(f"│ Max Distance:     {self.MAX_ROUTE_DISTANCE_KM} km")
        print(f"│ Live Traffic:     {self.USE_LIVE_TRAFFIC}")
        print(f"│ Multi-Slot:       {self.USE_MULTI_SLOT_TRAFFIC}")
        print(f"│ Cluster Method:   {self.CLUSTER_SEED_METHOD}")
        print(f"│ Vehicles:         {self.VEHICLE_COUNT}")
        print(f"│ Solver Timeout:   {self.MAX_SOLVER_TIME_SEC}s")
        print(f"│ Debug:            {self.DEBUG}")
        print(f"│ Input CSV:        {self.INPUT_CSV}")
        print(f"│ Output JSON:      {self.OUTPUT_JSON}")
        print(f"│ Output Map:       {self.OUTPUT_MAP_HTML}")
        print("└─────────────────────────────────────────────────┘\n")

#  SINGLETON INSTANCE
CFG = Config()
