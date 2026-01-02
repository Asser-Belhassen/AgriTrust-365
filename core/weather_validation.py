"""
PHASE 4.3: Hyper-local Weather Validation
==========================================
Cross-validates claim incidents with actual weather data.
Detects inconsistencies between claimed events and real conditions.
"""

import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
import requests


@dataclass
class WeatherValidationSchema:
    """
    Schema for weather validation request.
    """
    latitude: float
    longitude: float
    incident_date: str  # ISO format
    incident_type: str  # 'hail', 'drought', 'flood', 'frost', 'storm', 'fire'


@dataclass
class WeatherConditions:
    """
    Weather conditions for a specific location and time.
    """
    date: str
    # Precipitation
    rainfall_mm: float
    rainfall_assessment: str  # 'none', 'light', 'moderate', 'heavy', 'extreme'
    
    # Hail indicators
    hail_probability: float  # 0-1
    hail_detected: bool
    
    # Temperature
    temp_min_c: float
    temp_max_c: float
    temp_avg_c: float
    frost_detected: bool
    heat_extreme: bool
    
    # Wind
    wind_speed_kmh: float
    wind_gust_kmh: float
    storm_conditions: bool
    
    # Drought indicators
    drought_index: float  # 0-1, higher = more drought
    days_without_rain: int


@dataclass
class WeatherValidationResult:
    """
    Result of weather validation for a claim.
    """
    claim_type: str
    weather_conditions: WeatherConditions
    
    # Consistency assessment
    is_consistent: bool
    consistency_score: float  # 0-1, higher = more consistent
    inconsistency_flags: List[str]
    
    # Detailed explanation
    explanation: str
    recommendation: str


class WeatherValidator:
    """
    Validates insurance claims against actual weather conditions.
    
    Uses weather API to retrieve hyper-local conditions and compare
    against the type of incident claimed.
    """
    
    # Thresholds for weather-claim consistency
    HAIL_PROBABILITY_THRESHOLD = 0.3
    FLOOD_RAINFALL_THRESHOLD = 50  # mm
    DROUGHT_DAYS_THRESHOLD = 21
    FROST_TEMP_THRESHOLD = 0  # Celsius
    STORM_WIND_THRESHOLD = 60  # km/h
    HEAT_TEMP_THRESHOLD = 40  # Celsius
    
    def __init__(self):
        # OpenWeatherMap API (free tier available)
        self.api_key = os.environ.get("OPENWEATHER_API_KEY")
        self.api_base = "https://api.openweathermap.org/data/2.5"
        
        # Visual Crossing API (alternative, has historical data)
        self.vc_api_key = os.environ.get("VISUALCROSSING_API_KEY")
        self.vc_api_base = "https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline"
    
    def validate_claim(self, claim: Dict) -> WeatherValidationResult:
        """
        Main validation entry point.
        
        Args:
            claim: Claim dictionary with coordinates, date, and incident type
            
        Returns:
            WeatherValidationResult with consistency assessment
        """
        # Extract claim details
        lat = claim.get("latitude")
        lon = claim.get("longitude")
        incident_date = claim.get("date_sinistre", claim.get("incident_date"))
        incident_type = self._normalize_incident_type(
            claim.get("type_sinistre", claim.get("incident_type", "unknown"))
        )
        
        # Validate inputs
        if not all([lat, lon, incident_date]):
            return self._missing_data_result(incident_type)
        
        # Fetch weather data
        weather = self._fetch_weather_data(lat, lon, incident_date)
        
        # Validate consistency
        return self._assess_consistency(incident_type, weather)
    
    def _normalize_incident_type(self, raw_type: str) -> str:
        """Normalize incident type to standard categories."""
        raw_lower = raw_type.lower()
        
        type_mapping = {
            "grêle": "hail",
            "grele": "hail",
            "hail": "hail",
            "sécheresse": "drought",
            "secheresse": "drought",
            "drought": "drought",
            "inondation": "flood",
            "flood": "flood",
            "déluge": "flood",
            "gel": "frost",
            "frost": "frost",
            "froid": "frost",
            "tempête": "storm",
            "tempete": "storm",
            "storm": "storm",
            "vent": "storm",
            "incendie": "fire",
            "fire": "fire",
            "canicule": "heat",
            "heat": "heat",
            "chaleur": "heat"
        }
        
        for key, value in type_mapping.items():
            if key in raw_lower:
                return value
        
        return "unknown"
    
    def _fetch_weather_data(self, lat: float, lon: float, date_str: str) -> Optional[WeatherConditions]:
        """
        Fetch weather data with strict fallback logic.
        Strategy: Primary -> Secondary -> Simulation (if allowed) -> None
        """
        # 1. Try Primary Provider (Visual Crossing - Best Historical Data)
        if self.vc_api_key:
            try:
                # print(f"Trying Primary Provider (Visual Crossing) for {date_str}...") 
                return self._fetch_visual_crossing(lat, lon, date_str)
            except Exception as e:
                print(f"[Weather] Primary Provider Failed: {e}")
                # Log failure to metrics if we had the monitor imported
                pass

        # 2. Try Secondary Provider (OpenWeatherMap)
        if self.api_key:
            try:
                # print(f"Trying Secondary Provider (OpenWeatherMap) for {date_str}...")
                return self._fetch_openweathermap(lat, lon, date_str)
            except Exception as e:
                print(f"[Weather] Secondary Provider Failed: {e}")
        
        # 3. Last Resort: Simulation (fallback only if configured or no keys)
        # In production, we might want to return "weather_data_unavailable" instead of simulating.
        # But for this project context, simulation is a valid fallback.
        if not self.vc_api_key and not self.api_key:
             return self._simulate_weather(lat, lon, date_str)

        # If both providers failed and we have keys, we might still want to simulate 
        # to avoid blocking claims, OR return specific error as requested.
        # Rule: "If both providers fail → return weather_data_unavailable" (implied via None return here)
        print("[Weather] All providers failed.")
        return None  # Will be handled by caller

    def _fetch_visual_crossing(self, lat: float, lon: float, date_str: str) -> WeatherConditions:
        """Primary: Visual Crossing."""
        try:
            url = f"{self.vc_api_base}/{lat},{lon}/{date_str}"
            params = {
                "key": self.vc_api_key,
                "unitGroup": "metric",
                "include": "days",
                "contentType": "json"
            }
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            day_data = data.get("days", [{}])[0]
            
            # Normalize
            return self._normalize_vc_data(day_data, date_str)
            
        except Exception as e:
            raise Exception(f"Visual Crossing Error: {str(e)}")

    def _fetch_openweathermap(self, lat: float, lon: float, date_str: str) -> WeatherConditions:
        """Secondary: OpenWeatherMap."""
        try:
            dt = datetime.fromisoformat(date_str)
            timestamp = int(dt.timestamp())
            
            url = f"{self.api_base}/onecall/timemachine"
            params = {
                "lat": lat,
                "lon": lon,
                "dt": timestamp,
                "appid": self.api_key,
                "units": "metric"
            }
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            return self._normalize_owm_data(data, date_str)
            
        except Exception as e:
            raise Exception(f"OpenWeatherMap Error: {str(e)}")

    def _normalize_vc_data(self, day_data: Dict, date_str: str) -> WeatherConditions:
        """Map VC data to internal schema."""
        precip = float(day_data.get("precip", 0) or 0)
        temp_min = float(day_data.get("tempmin", 20))
        temp_max = float(day_data.get("tempmax", 30))
        wind = float(day_data.get("windspeed", 10))
        wind_gust = float(day_data.get("windgust", wind * 1.5))
        conditions = str(day_data.get("conditions", "")).lower()
        
        return WeatherConditions(
            date=date_str,
            rainfall_mm=precip,
            rainfall_assessment=self._assess_rainfall(precip),
            hail_probability=0.5 if "hail" in conditions else 0.1,
            hail_detected="hail" in conditions,
            temp_min_c=temp_min,
            temp_max_c=temp_max,
            temp_avg_c=(temp_min + temp_max) / 2,
            frost_detected=temp_min < self.FROST_TEMP_THRESHOLD,
            heat_extreme=temp_max > self.HEAT_TEMP_THRESHOLD,
            wind_speed_kmh=wind,
            wind_gust_kmh=wind_gust,
            storm_conditions=wind_gust > self.STORM_WIND_THRESHOLD,
            drought_index=max(0.0, min(1.0, (30 - precip) / 30)),
            days_without_rain=0 if precip > 1 else 1
        )

    def _normalize_owm_data(self, data: Dict, date_str: str) -> WeatherConditions:
        """Map OWM data to internal schema."""
        hourly = data.get("hourly", [])
        if not hourly:
             # Fallback if OWM returns no hourly data (happens on free tier sometimes)
             current = data.get("current", {})
             hourly = [current]
             
        temps = [h.get("temp", 20) for h in hourly]
        rain = sum([h.get("rain", {}).get("1h", 0) for h in hourly])
        wind = max([h.get("wind_speed", 0) * 3.6 for h in hourly]) # m/s -> km/h
        
        return WeatherConditions(
            date=date_str,
            rainfall_mm=rain,
            rainfall_assessment=self._assess_rainfall(rain),
            hail_probability=0.2 if rain > 20 else 0.05,
            hail_detected=False, # OWM doesn't easily give this history
            temp_min_c=min(temps),
            temp_max_c=max(temps),
            temp_avg_c=sum(temps) / len(temps),
            frost_detected=min(temps) < self.FROST_TEMP_THRESHOLD,
            heat_extreme=max(temps) > self.HEAT_TEMP_THRESHOLD,
            wind_speed_kmh=wind * 0.7,
            wind_gust_kmh=wind,
            storm_conditions=wind > self.STORM_WIND_THRESHOLD,
            drought_index=0.5, # Hard to estimate without longer history
            days_without_rain=0 if rain > 1 else 1
        )
    
    def _simulate_weather(self, lat: float, lon: float, date_str: str) -> WeatherConditions:
        """
        Simulate weather conditions for demo/testing.
        Uses deterministic pseudo-random based on coordinates and date.
        """
        import hashlib
        
        # Create deterministic seed
        seed_str = f"{lat:.2f}{lon:.2f}{date_str}"
        seed = int(hashlib.md5(seed_str.encode()).hexdigest()[:8], 16)
        
        # Pseudo-random values
        import random
        random.seed(seed)
        
        # Tunisia climate approximation
        month = int(date_str[5:7]) if len(date_str) > 6 else 6
        is_summer = month in [6, 7, 8]
        is_winter = month in [12, 1, 2]
        
        # Base temperatures by season
        if is_summer:
            base_temp = 30 + random.uniform(-5, 10)
        elif is_winter:
            base_temp = 12 + random.uniform(-5, 5)
        else:
            base_temp = 20 + random.uniform(-5, 5)
        
        rainfall = random.expovariate(0.1) if random.random() > 0.7 else 0
        wind = 10 + random.expovariate(0.1)
        
        return WeatherConditions(
            date=date_str,
            rainfall_mm=min(rainfall, 100),
            rainfall_assessment=self._assess_rainfall(rainfall),
            hail_probability=0.1 if rainfall > 20 else 0.02,
            hail_detected=random.random() < 0.05,
            temp_min_c=base_temp - 8,
            temp_max_c=base_temp + 5,
            temp_avg_c=base_temp,
            frost_detected=base_temp < self.FROST_TEMP_THRESHOLD + 5,
            heat_extreme=base_temp > self.HEAT_TEMP_THRESHOLD - 5,
            wind_speed_kmh=wind,
            wind_gust_kmh=wind * 1.5,
            storm_conditions=wind > 40,
            drought_index=0.7 if is_summer else 0.3,
            days_without_rain=random.randint(0, 20) if is_summer else random.randint(0, 5)
        )
    
    def _assess_rainfall(self, mm: float) -> str:
        """Classify rainfall amount."""
        if mm < 1:
            return "none"
        elif mm < 10:
            return "light"
        elif mm < 30:
            return "moderate"
        elif mm < 60:
            return "heavy"
        else:
            return "extreme"
    
    def _assess_consistency(self, incident_type: str, weather: WeatherConditions) -> WeatherValidationResult:
        """
        Compare claimed incident type against actual weather conditions.
        """
        flags = []
        score = 0.5  # Start neutral
        explanations = []
        
        if weather is None:
             return self._missing_data_result(incident_type)

        # Check each incident type against conditions
        if incident_type == "hail":
            if weather.hail_detected:
                score += 0.4
                explanations.append("Grêle confirmée par les données météo")
            elif weather.hail_probability > self.HAIL_PROBABILITY_THRESHOLD:
                score += 0.2
                explanations.append(f"Probabilité de grêle modérée ({weather.hail_probability:.0%})")
            else:
                score -= 0.3
                flags.append("NO_HAIL_CONDITIONS")
                explanations.append(
                    f"Aucune condition de grêle détectée (probabilité: {weather.hail_probability:.0%})"
                )
        
        elif incident_type == "flood":
            if weather.rainfall_mm >= self.FLOOD_RAINFALL_THRESHOLD:
                score += 0.4
                explanations.append(f"Précipitations importantes ({weather.rainfall_mm:.0f}mm) compatibles avec inondation")
            elif weather.rainfall_assessment in ["moderate", "heavy"]:
                score += 0.1
                explanations.append(f"Pluies modérées ({weather.rainfall_mm:.0f}mm)")
            else:
                score -= 0.35
                flags.append("INSUFFICIENT_RAINFALL")
                explanations.append(
                    f"Précipitations insuffisantes ({weather.rainfall_mm:.0f}mm) pour une inondation"
                )
        
        elif incident_type == "drought":
            if weather.drought_index > 0.6:
                score += 0.3
                explanations.append(f"Indices de sécheresse élevés ({weather.drought_index:.0%})")
            elif weather.days_without_rain >= self.DROUGHT_DAYS_THRESHOLD:
                score += 0.4
                explanations.append(f"{weather.days_without_rain} jours sans pluie significative")
            else:
                score -= 0.2
                flags.append("NO_DROUGHT_CONDITIONS")
                explanations.append("Les indices météo ne confirment pas une sécheresse")
        
        elif incident_type == "frost":
            if weather.frost_detected:
                score += 0.45
                explanations.append(f"Gel confirmé (température min: {weather.temp_min_c:.1f}°C)")
            elif weather.temp_min_c < 5:
                score += 0.1
                explanations.append(f"Températures basses mais pas de gel ({weather.temp_min_c:.1f}°C)")
            else:
                score -= 0.4
                flags.append("NO_FROST_CONDITIONS")
                explanations.append(
                    f"Aucun gel détecté (température min: {weather.temp_min_c:.1f}°C)"
                )
        
        elif incident_type == "storm":
            if weather.storm_conditions:
                score += 0.4
                explanations.append(f"Conditions de tempête confirmées (rafales: {weather.wind_gust_kmh:.0f} km/h)")
            elif weather.wind_gust_kmh > 40:
                score += 0.15
                explanations.append(f"Vents forts ({weather.wind_gust_kmh:.0f} km/h)")
            else:
                score -= 0.3
                flags.append("NO_STORM_CONDITIONS")
                explanations.append(
                    f"Pas de tempête détectée (vent max: {weather.wind_gust_kmh:.0f} km/h)"
                )
        
        elif incident_type == "heat":
            if weather.heat_extreme:
                score += 0.4
                explanations.append(f"Canicule confirmée ({weather.temp_max_c:.1f}°C)")
            elif weather.temp_max_c > 35:
                score += 0.2
                explanations.append(f"Températures élevées ({weather.temp_max_c:.1f}°C)")
            else:
                score -= 0.3
                flags.append("NO_HEAT_CONDITIONS")
                explanations.append(
                    f"Pas de canicule ({weather.temp_max_c:.1f}°C)"
                )
        
        else:
            explanations.append(f"Type d'incident '{incident_type}' non reconnu pour validation météo")
        
        # Normalize score
        score = max(0.0, min(1.0, score))
        is_consistent = score >= 0.4 and len(flags) == 0
        
        # Generate recommendation
        if score >= 0.7:
            recommendation = "Conditions météo cohérentes avec le sinistre déclaré"
        elif score >= 0.4:
            recommendation = "Conditions météo partiellement cohérentes - vérification recommandée"
        else:
            recommendation = "⚠️ Incohérence météo détectée - investigation approfondie requise"
        
        return WeatherValidationResult(
            claim_type=incident_type,
            weather_conditions=weather,
            is_consistent=is_consistent,
            consistency_score=score,
            inconsistency_flags=flags,
            explanation=" | ".join(explanations),
            recommendation=recommendation
        )
    
    def _missing_data_result(self, incident_type: str) -> WeatherValidationResult:
        """Return when location/date data is missing."""
        return WeatherValidationResult(
            claim_type=incident_type,
            weather_conditions=WeatherConditions(
                date="N/A",
                rainfall_mm=0,
                rainfall_assessment="unknown",
                hail_probability=0,
                hail_detected=False,
                temp_min_c=0,
                temp_max_c=0,
                temp_avg_c=0,
                frost_detected=False,
                heat_extreme=False,
                wind_speed_kmh=0,
                wind_gust_kmh=0,
                storm_conditions=False,
                drought_index=0,
                days_without_rain=0
            ),
            is_consistent=True,  # Cannot invalidate without data
            consistency_score=0.5,
            inconsistency_flags=["MISSING_LOCATION_DATA"],
            explanation="Coordonnées GPS ou date manquantes pour la validation météo",
            recommendation="Ajouter les coordonnées GPS pour activer la validation météo"
        )


def validate_claim_weather(claim: Dict) -> Dict:
    """
    Main entry point for weather validation.
    
    Args:
        claim: Claim dictionary with lat/lon, date, and incident type
        
    Returns:
        Dictionary with validation results
    """
    validator = WeatherValidator()
    result = validator.validate_claim(claim)
    
    # Safely convert to dict
    try:
        from dataclasses import is_dataclass
        if is_dataclass(result.weather_conditions):
            weather_data = asdict(result.weather_conditions)
        else:
            weather_data = result.weather_conditions if isinstance(result.weather_conditions, dict) else {}
    except Exception as e:
        print(f"Error converting weather validation result: {e}")
        weather_data = {}

    return {
        "weather_validation": weather_data,
        "is_consistent": result.is_consistent,
        "consistency_score": result.consistency_score,
        "inconsistency_flags": result.inconsistency_flags,
        "explanation": result.explanation,
        "recommendation": result.recommendation
    }
