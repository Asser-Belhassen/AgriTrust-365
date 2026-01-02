from core.climate_lookup import ClimateLookup
from core.satellite import SatelliteValidator
from core.pricing import compute_pure_premium, compute_technical_premium
import sys
from pathlib import Path

import pandas as pd
cl = pd.read_csv("data/climate.csv")
print(cl[["annee","saison","gouvernorat","delegation","region"]].head(10))
print("Unique saison:", cl["saison"].dropna().astype(str).str.lower().unique()[:20])



ROOT = Path(__file__).resolve().parents[1]  # .../FINAL
sys.path.insert(0, str(ROOT))
clim = ClimateLookup("data/climate.csv")
sat = SatelliteValidator(clim)

# Example farmer claim (must contain keys + ndvi_mean)
farmer = {
    "annee": 2024,
    "saison": "summer",
    "gouvernorat": "Sfax",
    "delegation": "Sakiet Ezzit",
    "region": "Centre",
    "ndvi_mean": 0.32,
    "probability_sinistre": 0.25,
    "montant_indemnisation_tnd": 4000
}

sat_res = sat.compute(farmer)

pure = compute_pure_premium(
    probability_sinistre=farmer["probability_sinistre"],
    expected_loss=farmer["montant_indemnisation_tnd"]
)

tech = compute_technical_premium(pure, sat_res["satellite_score"])

print("Satellite:", sat_res)
print("Pure premium:", pure)
print("Technical premium:", tech)
