import sys
from pathlib import Path
from core.climate_lookup import ClimateLookup
from core.satellite import SatelliteValidator
from core.rl_decision import ClaimTriageRL
from core.pricing import compute_pure_premium, compute_technical_premium
from core.clustering import actuarial_pricing_engine
from database import get_all_claims

# Path setup
ROOT_DIR = Path(__file__).parent.parent
DATA_DIR = ROOT_DIR / "data"

# Initialize components
try:
    climate_lookup = ClimateLookup(str(DATA_DIR / "climate.csv"))
    satellite = SatelliteValidator(climate_lookup)
except Exception as e:
    print(f"Warning: Could not initialize satellite validator: {e}")
    climate_lookup = None
    satellite = None

rl = ClaimTriageRL()

def get_db():
    return get_all_claims()
