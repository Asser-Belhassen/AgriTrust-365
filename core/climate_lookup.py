import pandas as pd

CLIMATE_KEYS = ["annee", "saison", "gouvernorat", "delegation", "region"]

def norm(x):
    """Normalize keys to avoid mismatches (case, spaces, accents-like issues)."""
    if x is None:
        return None
    s = str(x).strip().lower()
    return s

class ClimateLookup:
    def __init__(self, climate_csv_path: str):
        self.climate = pd.read_csv(climate_csv_path)

        # normalize keys in climate table
        for k in CLIMATE_KEYS:
            if k in self.climate.columns:
                self.climate[k] = self.climate[k].apply(norm)

        self.lookup = self.climate.set_index(CLIMATE_KEYS)

    def fetch(self, farmer_dict: dict):
        # normalize keys coming from farmer/claim dict
        key = tuple(norm(farmer_dict.get(k)) for k in CLIMATE_KEYS)
        try:
            row = self.lookup.loc[key]
            # if multiple rows match, take the first
            if hasattr(row, "iloc"):
                return row.iloc[0]
            return row
        except KeyError:
            return None
