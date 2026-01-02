"""
WEATHER FORECAST API INTEGRATION
================================
Real weather forecast APIs for preventive alerts.
Supports: OpenWeatherMap, Visual Crossing, Meteo TN (mock)
"""

import os
import requests
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
from enum import Enum
import json


class WeatherProvider(str, Enum):
    """Available weather forecast providers."""
    OPENWEATHERMAP = "openweathermap"
    VISUALCROSSING = "visualcrossing"
    METEO_TN = "meteo_tn"  # Mock for Tunisia-specific


@dataclass
class ForecastRisk:
    """A forecasted weather risk."""
    event_type: str          # hail, drought, frost, heat, storm, flood
    risk_level: str          # low, moderate, high, critical
    probability: float       # 0-1
    forecast_time: datetime  # When it's expected
    duration_hours: int      # Expected duration
    details: Dict            # Raw data from API


@dataclass
class WeatherForecast:
    """Complete weather forecast for a location."""
    latitude: float
    longitude: float
    location_name: str
    forecast_date: datetime
    provider: str
    
    # Current conditions
    temperature_c: float
    humidity_percent: float
    wind_speed_kmh: float
    precipitation_mm: float
    
    # Identified risks
    risks: List[ForecastRisk]
    
    # Raw API response
    raw_data: Dict = None


class OpenWeatherMapClient:
    """
    OpenWeatherMap API client for weather forecasts.
    https://openweathermap.org/api/one-call-3
    """
    
    BASE_URL = "https://api.openweathermap.org/data/3.0/onecall"
    FORECAST_URL = "https://api.openweathermap.org/data/2.5/forecast"
    
    def __init__(self):
        self.api_key = os.environ.get("OPENWEATHER_API_KEY")
    
    def is_configured(self) -> bool:
        return bool(self.api_key)
    
    def get_forecast(self, lat: float, lon: float) -> Optional[WeatherForecast]:
        """Get 5-day forecast for location."""
        if not self.is_configured():
            return None
        
        try:
            response = requests.get(
                self.FORECAST_URL,
                params={
                    "lat": lat,
                    "lon": lon,
                    "appid": self.api_key,
                    "units": "metric",
                    "cnt": 40  # 5 days, 3-hour steps
                },
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            
            return self._parse_forecast(lat, lon, data)
            
        except Exception as e:
            print(f"[WeatherAPI] OpenWeatherMap error: {e}")
            return None
    
    def _parse_forecast(self, lat: float, lon: float, data: Dict) -> WeatherForecast:
        """Parse OpenWeatherMap response into WeatherForecast."""
        city_name = data.get("city", {}).get("name", "Unknown")
        forecasts = data.get("list", [])
        
        # Get current/first forecast
        current = forecasts[0] if forecasts else {}
        main = current.get("main", {})
        wind = current.get("wind", {})
        rain = current.get("rain", {})
        
        # Detect risks from forecast data
        risks = self._detect_risks(forecasts)
        
        return WeatherForecast(
            latitude=lat,
            longitude=lon,
            location_name=city_name,
            forecast_date=datetime.now(),
            provider=WeatherProvider.OPENWEATHERMAP.value,
            temperature_c=main.get("temp", 20),
            humidity_percent=main.get("humidity", 50),
            wind_speed_kmh=wind.get("speed", 0) * 3.6,  # m/s to km/h
            precipitation_mm=rain.get("3h", 0),
            risks=risks,
            raw_data=data
        )
    
    def _detect_risks(self, forecasts: List[Dict]) -> List[ForecastRisk]:
        """Detect weather risks from forecast data."""
        risks = []
        
        for fc in forecasts:
            dt = datetime.fromtimestamp(fc.get("dt", 0))
            main = fc.get("main", {})
            weather = fc.get("weather", [{}])[0]
            wind = fc.get("wind", {})
            rain = fc.get("rain", {})
            snow = fc.get("snow", {})
            
            temp = main.get("temp", 20)
            temp_min = main.get("temp_min", 20)
            wind_speed = wind.get("speed", 0) * 3.6
            precip = rain.get("3h", 0) + snow.get("3h", 0)
            weather_id = weather.get("id", 800)
            weather_main = weather.get("main", "").lower()
            
            # FROST detection
            if temp_min < 0:
                severity = "critical" if temp_min < -5 else "high" if temp_min < -2 else "moderate"
                risks.append(ForecastRisk(
                    event_type="frost",
                    risk_level=severity,
                    probability=0.85 if temp_min < -2 else 0.6,
                    forecast_time=dt,
                    duration_hours=3,
                    details={"temp_min": temp_min}
                ))
            
            # HEAT detection
            if temp > 38:
                severity = "critical" if temp > 45 else "high" if temp > 42 else "moderate"
                risks.append(ForecastRisk(
                    event_type="heat",
                    risk_level=severity,
                    probability=0.9,
                    forecast_time=dt,
                    duration_hours=6,
                    details={"temp": temp}
                ))
            
            # STORM detection (wind)
            if wind_speed > 60:
                severity = "critical" if wind_speed > 100 else "high" if wind_speed > 80 else "moderate"
                risks.append(ForecastRisk(
                    event_type="storm",
                    risk_level=severity,
                    probability=0.75,
                    forecast_time=dt,
                    duration_hours=3,
                    details={"wind_speed_kmh": wind_speed}
                ))
            
            # HAIL detection (thunderstorm with rain)
            if 200 <= weather_id < 300:  # Thunderstorm category
                probability = 0.4  # Base probability
                if precip > 10:
                    probability = 0.6
                if temp < 25 and precip > 5:  # Hail more likely with cooler temps
                    probability = 0.7
                
                risks.append(ForecastRisk(
                    event_type="hail",
                    risk_level="high" if probability > 0.5 else "moderate",
                    probability=probability,
                    forecast_time=dt,
                    duration_hours=2,
                    details={"weather_id": weather_id, "precip": precip}
                ))
            
            # FLOOD detection (heavy rain)
            if precip > 50:
                severity = "critical" if precip > 100 else "high" if precip > 70 else "moderate"
                risks.append(ForecastRisk(
                    event_type="flood",
                    risk_level=severity,
                    probability=0.8,
                    forecast_time=dt,
                    duration_hours=6,
                    details={"precipitation_mm": precip}
                ))
        
        # Deduplicate risks by type and time (keep highest severity)
        unique_risks = {}
        for risk in risks:
            key = (risk.event_type, risk.forecast_time.date())
            if key not in unique_risks or self._severity_rank(risk.risk_level) > self._severity_rank(unique_risks[key].risk_level):
                unique_risks[key] = risk
        
        return list(unique_risks.values())
    
    def _severity_rank(self, level: str) -> int:
        return {"low": 1, "moderate": 2, "high": 3, "critical": 4}.get(level, 0)


class VisualCrossingClient:
    """
    Visual Crossing Weather API client.
    https://www.visualcrossing.com/weather-api
    """
    
    BASE_URL = "https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline"
    
    def __init__(self):
        self.api_key = os.environ.get("VISUALCROSSING_API_KEY")
    
    def is_configured(self) -> bool:
        return bool(self.api_key)
    
    def get_forecast(self, lat: float, lon: float) -> Optional[WeatherForecast]:
        """Get 7-day forecast."""
        if not self.is_configured():
            return None
        
        try:
            response = requests.get(
                f"{self.BASE_URL}/{lat},{lon}",
                params={
                    "key": self.api_key,
                    "unitGroup": "metric",
                    "include": "days,hours,alerts",
                    "contentType": "json"
                },
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            
            return self._parse_forecast(lat, lon, data)
            
        except Exception as e:
            print(f"[WeatherAPI] Visual Crossing error: {e}")
            return None
    
    def _parse_forecast(self, lat: float, lon: float, data: Dict) -> WeatherForecast:
        """Parse Visual Crossing response."""
        location = data.get("resolvedAddress", "Unknown")
        current = data.get("currentConditions", {})
        days = data.get("days", [])
        
        risks = []
        
        for day in days[:7]:
            dt = datetime.strptime(day.get("datetime", ""), "%Y-%m-%d")
            
            # Check conditions
            temp_max = day.get("tempmax", 25)
            temp_min = day.get("tempmin", 15)
            precip = day.get("precip", 0) or 0
            wind = day.get("windgust", 0) or 0
            conditions = day.get("conditions", "").lower()
            
            # FROST
            if temp_min < 0:
                risks.append(ForecastRisk(
                    event_type="frost",
                    risk_level="high" if temp_min < -3 else "moderate",
                    probability=0.8,
                    forecast_time=dt,
                    duration_hours=8,
                    details={"temp_min": temp_min}
                ))
            
            # HEAT
            if temp_max > 40:
                risks.append(ForecastRisk(
                    event_type="heat",
                    risk_level="critical" if temp_max > 45 else "high",
                    probability=0.9,
                    forecast_time=dt,
                    duration_hours=8,
                    details={"temp_max": temp_max}
                ))
            
            # STORM
            if wind > 60:
                risks.append(ForecastRisk(
                    event_type="storm",
                    risk_level="high" if wind > 80 else "moderate",
                    probability=0.7,
                    forecast_time=dt,
                    duration_hours=6,
                    details={"wind_gust": wind}
                ))
            
            # HAIL (thunderstorm conditions)
            if "thunder" in conditions or "hail" in conditions:
                risks.append(ForecastRisk(
                    event_type="hail",
                    risk_level="high" if "hail" in conditions else "moderate",
                    probability=0.6 if "hail" in conditions else 0.35,
                    forecast_time=dt,
                    duration_hours=3,
                    details={"conditions": conditions}
                ))
            
            # FLOOD
            if precip > 50:
                risks.append(ForecastRisk(
                    event_type="flood",
                    risk_level="high" if precip > 80 else "moderate",
                    probability=0.75,
                    forecast_time=dt,
                    duration_hours=12,
                    details={"precip_mm": precip}
                ))
        
        return WeatherForecast(
            latitude=lat,
            longitude=lon,
            location_name=location,
            forecast_date=datetime.now(),
            provider=WeatherProvider.VISUALCROSSING.value,
            temperature_c=current.get("temp", 20),
            humidity_percent=current.get("humidity", 50),
            wind_speed_kmh=current.get("windspeed", 0),
            precipitation_mm=current.get("precip", 0) or 0,
            risks=risks,
            raw_data=data
        )


class TunisiaWeatherSimulator:
    """
    Simulated weather data for Tunisia.
    Uses realistic patterns based on region and season.
    Fallback when no API is configured.
    """
    
    # Tunisia regional climate patterns
    REGIONAL_PATTERNS = {
        "Tunis": {"avg_temp": 18, "rain_season": [10, 11, 12, 1, 2, 3], "storm_prob": 0.15},
        "Sfax": {"avg_temp": 20, "rain_season": [10, 11, 12, 1, 2], "storm_prob": 0.12},
        "Sousse": {"avg_temp": 19, "rain_season": [10, 11, 12, 1, 2, 3], "storm_prob": 0.13},
        "Kairouan": {"avg_temp": 19, "rain_season": [9, 10, 11, 12, 1, 2], "storm_prob": 0.10},
        "Gabès": {"avg_temp": 21, "rain_season": [10, 11, 12, 1, 2], "storm_prob": 0.08},
        "Bizerte": {"avg_temp": 17, "rain_season": [9, 10, 11, 12, 1, 2, 3, 4], "storm_prob": 0.18},
        "Béja": {"avg_temp": 17, "rain_season": [9, 10, 11, 12, 1, 2, 3], "storm_prob": 0.15},
        "Jendouba": {"avg_temp": 18, "rain_season": [9, 10, 11, 12, 1, 2, 3], "storm_prob": 0.16},
        "Kef": {"avg_temp": 16, "rain_season": [9, 10, 11, 12, 1, 2, 3], "storm_prob": 0.12, "frost_prob": 0.25},
        "Siliana": {"avg_temp": 17, "rain_season": [9, 10, 11, 12, 1, 2, 3], "storm_prob": 0.11, "frost_prob": 0.20},
        "Kasserine": {"avg_temp": 15, "rain_season": [9, 10, 11, 12, 1, 2, 3], "storm_prob": 0.10, "frost_prob": 0.30},
        "Gafsa": {"avg_temp": 19, "rain_season": [10, 11, 12, 1, 2], "storm_prob": 0.08},
        "Tozeur": {"avg_temp": 22, "rain_season": [11, 12, 1], "storm_prob": 0.05, "heat_prob": 0.35},
        "Kébili": {"avg_temp": 23, "rain_season": [11, 12, 1], "storm_prob": 0.04, "heat_prob": 0.40},
        "Médenine": {"avg_temp": 21, "rain_season": [10, 11, 12, 1], "storm_prob": 0.06},
        "Tataouine": {"avg_temp": 22, "rain_season": [10, 11, 12], "storm_prob": 0.04, "heat_prob": 0.30},
    }
    
    def get_forecast(self, lat: float, lon: float, region: str = None) -> WeatherForecast:
        """Generate simulated forecast based on Tunisia patterns."""
        import random
        
        # Find closest region pattern
        if not region or region not in self.REGIONAL_PATTERNS:
            region = self._closest_region(lat, lon)
        
        pattern = self.REGIONAL_PATTERNS.get(region, self.REGIONAL_PATTERNS["Sfax"])
        current_month = datetime.now().month
        
        # Base temperature with seasonal adjustment
        season_adj = 10 * math.sin((current_month - 4) * math.pi / 6)  # Peak in July
        temp = pattern["avg_temp"] + season_adj + random.uniform(-3, 3)
        
        risks = []
        
        # Generate risks for next 5 days
        for days_ahead in range(1, 6):
            forecast_time = datetime.now() + timedelta(days=days_ahead)
            
            # FROST risk (winter, highland regions)
            frost_prob = pattern.get("frost_prob", 0.05)
            if current_month in [12, 1, 2] and random.random() < frost_prob:
                risks.append(ForecastRisk(
                    event_type="frost",
                    risk_level="high" if temp < 3 else "moderate",
                    probability=0.7,
                    forecast_time=forecast_time,
                    duration_hours=8,
                    details={"simulated": True, "region": region}
                ))
            
            # HEAT risk (summer, southern regions)
            heat_prob = pattern.get("heat_prob", 0.15) if current_month in [6, 7, 8] else 0.02
            if random.random() < heat_prob:
                risks.append(ForecastRisk(
                    event_type="heat",
                    risk_level="critical" if temp > 40 else "high",
                    probability=0.85,
                    forecast_time=forecast_time,
                    duration_hours=10,
                    details={"simulated": True, "region": region}
                ))
            
            # STORM/HAIL risk (rainy season)
            if current_month in pattern["rain_season"]:
                if random.random() < pattern["storm_prob"]:
                    risks.append(ForecastRisk(
                        event_type="hail" if random.random() < 0.3 else "storm",
                        risk_level="high" if random.random() < 0.4 else "moderate",
                        probability=0.6,
                        forecast_time=forecast_time,
                        duration_hours=4,
                        details={"simulated": True, "region": region}
                    ))
            
            # FLOOD risk (heavy rain season)
            if current_month in [9, 10, 11] and random.random() < 0.08:
                risks.append(ForecastRisk(
                    event_type="flood",
                    risk_level="high",
                    probability=0.5,
                    forecast_time=forecast_time,
                    duration_hours=12,
                    details={"simulated": True, "region": region}
                ))
        
        return WeatherForecast(
            latitude=lat,
            longitude=lon,
            location_name=region,
            forecast_date=datetime.now(),
            provider=WeatherProvider.METEO_TN.value,
            temperature_c=round(temp, 1),
            humidity_percent=random.randint(40, 80),
            wind_speed_kmh=random.randint(5, 30),
            precipitation_mm=random.uniform(0, 10) if current_month in pattern["rain_season"] else 0,
            risks=risks,
            raw_data={"simulated": True, "region": region, "pattern": pattern}
        )
    
    def _closest_region(self, lat: float, lon: float) -> str:
        """Find closest region based on approximate coordinates."""
        # Approximate region centers
        coords = {
            "Tunis": (36.8, 10.2),
            "Sfax": (34.7, 10.8),
            "Sousse": (35.8, 10.6),
            "Kairouan": (35.7, 10.1),
            "Gabès": (33.9, 10.1),
            "Bizerte": (37.3, 9.9),
            "Béja": (36.7, 9.2),
            "Kasserine": (35.2, 8.8),
            "Gafsa": (34.4, 8.8),
            "Tozeur": (33.9, 8.1),
        }
        
        min_dist = float('inf')
        closest = "Sfax"
        
        for region, (r_lat, r_lon) in coords.items():
            dist = math.sqrt((lat - r_lat)**2 + (lon - r_lon)**2)
            if dist < min_dist:
                min_dist = dist
                closest = region
        
        return closest


# Import math for TunisiaWeatherSimulator
import math


class WeatherForecastService:
    """
    Main service for getting weather forecasts.
    Uses available APIs with fallback to simulation.
    """
    
    def __init__(self):
        self.openweather = OpenWeatherMapClient()
        self.visualcrossing = VisualCrossingClient()
        self.simulator = TunisiaWeatherSimulator()
    
    def get_forecast(self, lat: float, lon: float, region: str = None) -> WeatherForecast:
        """
        Get weather forecast using best available source.
        Falls back to simulation if no API configured.
        """
        # Try OpenWeatherMap first
        if self.openweather.is_configured():
            forecast = self.openweather.get_forecast(lat, lon)
            if forecast:
                return forecast
        
        # Try Visual Crossing
        if self.visualcrossing.is_configured():
            forecast = self.visualcrossing.get_forecast(lat, lon)
            if forecast:
                return forecast
        
        # Fallback to simulation
        print("[WeatherAPI] Using Tunisia weather simulation (no API configured)")
        return self.simulator.get_forecast(lat, lon, region)
    
    def get_risks_for_parcels(self, parcels: List[Dict]) -> Dict[str, List[ForecastRisk]]:
        """
        Get weather risks for multiple parcels.
        
        Args:
            parcels: List of {"parcel_id": str, "lat": float, "lon": float, "region": str}
            
        Returns:
            Dict mapping parcel_id to list of risks
        """
        results = {}
        
        for parcel in parcels:
            parcel_id = parcel.get("parcel_id", "UNKNOWN")
            lat = parcel.get("lat", 34.0)
            lon = parcel.get("lon", 9.0)
            region = parcel.get("region")
            
            forecast = self.get_forecast(lat, lon, region)
            results[parcel_id] = forecast.risks
        
        return results
    
    def should_send_alert(self, risk: ForecastRisk) -> bool:
        """Determine if a risk warrants sending an alert."""
        # Always alert on critical
        if risk.risk_level == "critical":
            return True
        
        # Alert on high if probability > 50%
        if risk.risk_level == "high" and risk.probability > 0.5:
            return True
        
        # Alert on moderate only for hail (high damage potential)
        if risk.risk_level == "moderate" and risk.event_type == "hail" and risk.probability > 0.5:
            return True
        
        return False


# Convenience function
def get_weather_service() -> WeatherForecastService:
    """Get the weather forecast service instance."""
    return WeatherForecastService()


if __name__ == "__main__":
    # Test the service
    print("=" * 50)
    print("🌤️ WEATHER FORECAST SERVICE TEST")
    print("=" * 50)
    
    service = get_weather_service()
    
    # Test for Sfax region
    forecast = service.get_forecast(34.7, 10.8, "Sfax")
    
    print(f"\n📍 Location: {forecast.location_name}")
    print(f"🌡️ Temperature: {forecast.temperature_c}°C")
    print(f"💨 Wind: {forecast.wind_speed_kmh} km/h")
    print(f"💧 Precipitation: {forecast.precipitation_mm} mm")
    print(f"📡 Provider: {forecast.provider}")
    
    print(f"\n⚠️ Detected Risks ({len(forecast.risks)}):")
    for risk in forecast.risks:
        print(f"   • {risk.event_type.upper()} ({risk.risk_level})")
        print(f"     Probability: {risk.probability:.0%}")
        print(f"     Expected: {risk.forecast_time.strftime('%Y-%m-%d %H:%M')}")
        print(f"     Alert needed: {'✅ YES' if service.should_send_alert(risk) else '❌ No'}")
