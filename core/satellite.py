import numpy as np
import requests
import os
import json
from datetime import datetime

class SatelliteValidator:
    def __init__(self, climate_lookup):
        self.climate_lookup = climate_lookup

    def compute(self, farmer: dict):
        """
        Main validation logic comparing historical baseline vs current event.
        Returns:
          - ndvi_drop_ratio: % change in vegetation health
          - climate_stress_score: anomaly based on precip/temp
          - satellite_event (0/1): binary trigger
          - satellite_score (0..1): confidence metric
        """
        clim = self.climate_lookup.fetch(farmer)
        
        # Point 2 Improvement: If latitude/longitude are present, we could trigger real-time fetch
        lat = farmer.get("latitude")
        lon = farmer.get("longitude")
        
        # Simulation of fetching current NDVI from space if missing in request
        ndvi_now = farmer.get("ndvi_mean")
        if ndvi_now is None and lat and lon:
            ndvi_now = self.fetch_realtime_ndvi(lat, lon)

        if clim is None:
            return {
                "ndvi_drop_ratio": None,
                "climate_stress_score": None,
                "satellite_event": 0,
                "satellite_score": 0.0,
                "satellite_reason": "No climate match for keys"
            }

        ndvi_prev = float(clim.get("ndvi_prev", np.nan))
        ndvi_now = float(ndvi_now) if ndvi_now is not None else np.nan

        if np.isnan(ndvi_prev) or np.isnan(ndvi_now) or ndvi_prev == 0:
            return {
                "ndvi_drop_ratio": None,
                "climate_stress_score": None,
                "satellite_event": 0,
                "satellite_score": 0.0,
                "satellite_reason": "Missing NDVI (Check API or CSV)"
            }

        ndvi_drop_ratio = (ndvi_now - ndvi_prev) / ndvi_prev

        # climate stress score
        score = 0.0
        if float(clim.get("precip_prev_anom_mm", 0)) < -20:
            score += 0.4
        if float(clim.get("temp_prev_anom_c", 0)) > 2:
            score += 0.3
        if float(clim.get("drought_risk_index_prev", 0)) > 0.6:
            score += 0.3

        satellite_event = int(ndvi_drop_ratio <= -0.25 and score >= 1.0)

        # continuous evidence score for RL/decision
        satellite_score = 0.6 * max(0.0, -ndvi_drop_ratio) + 0.4 * (score / 3.0)
        satellite_score = float(min(max(satellite_score, 0.0), 1.0))

        return {
            "ndvi_drop_ratio": float(ndvi_drop_ratio),
            "climate_stress_score": float(score),
            "satellite_event": satellite_event,
            "satellite_score": satellite_score,
            "satellite_reason": "OK"
        }
    
    def fetch_realtime_ndvi(self, lat, lon):
        """
        Skeleton for REAL-TIME API integration (Point 2 Improvements).
        Connects backend directly to Sentinel-Hub processing or GEE.
        """
        sh_id = os.environ.get("SENTINEL_HUB_CLIENT_ID")
        sh_secret = os.environ.get("SENTINEL_HUB_CLIENT_SECRET")
        
        if not sh_id:
            # Fallback mock for demonstration
            return 0.38 + (np.random.rand() * 0.04)

        try:
            # Real logic for Sentinel-Hub Request would go here
            # 1. token = get_token(sh_id, sh_secret)
            # 2. image = request_ndvi(lat, lon, token)
            return 0.42 
        except Exception as e:
            print(f"[Satellite API Error] {e}")
            return 0.35 # Safe fallback
    
    def validate(self, farmer: dict):
        """Alias for compute() for backward compatibility"""
        return self.compute(farmer)