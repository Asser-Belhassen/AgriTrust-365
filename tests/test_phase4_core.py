"""
Phase 4 Tests: Core Components
==============================
Tests for:
1. NDVI Time-series Analysis
2. Weather Validation (with fallback)
3. Feedback Learning (Rewards)
"""

import unittest
from unittest.mock import MagicMock, patch
import sys
import os
from datetime import datetime, timedelta
from pathlib import Path

# Add project root and core to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Import modules to test
from core.ndvi_timeseries import NDVITimeSeriesAnalyzer, NDVITemporalFeatures
from core.weather_validation import WeatherValidator, WeatherConditions, WeatherValidationResult
from core.feedback_learning import FeedbackDatabase, ContextualBanditLearner


class TestNDVITimeSeries(unittest.TestCase):
    """Test NDVI anomaly detection logic."""
    
    def setUp(self):
        self.analyzer = NDVITimeSeriesAnalyzer()
    
    def test_sharp_drop_anomaly(self):
        """Test detection of sharp drop (e.g. hail/flood)."""
        # Create a time series with a sudden drop
        dates = [
            (datetime.now() - timedelta(days=x)).isoformat() 
            for x in reversed(range(10))
        ]
        # 0.8 -> 0.4 drop at index -2
        values = [0.8, 0.81, 0.79, 0.82, 0.80, 0.78, 0.81, 0.80, 0.40, 0.38]
        
        # Analyzer expects NDVITimeSeriesSchema
        # We need to mock the schema object
        mock_schema = MagicMock()
        mock_schema.ndvi_values = values
        mock_schema.timestamps = dates
        
        result = self.analyzer.analyze(mock_schema)
        
        
        self.assertTrue(result.sudden_drop_detected)
        self.assertNotIn("NO_VISIBLE_DAMAGE", result.anomaly_flags)
        
        # Check magnitude is significant (negative value)
        self.assertLess(result.sudden_drop_magnitude, -0.3)

    def test_normal_curve(self):
        """Test normal varying curve."""
        dates = [
            (datetime.now() - timedelta(days=x)).isoformat() 
            for x in reversed(range(10))
        ]
        # Smooth variation
        values = [0.4, 0.42, 0.45, 0.48, 0.50, 0.52, 0.53, 0.55, 0.54, 0.55]
        
        mock_schema = MagicMock()
        mock_schema.ndvi_values = values
        mock_schema.timestamps = dates
        
        result = self.analyzer.analyze(mock_schema)
        
        self.assertFalse(result.sudden_drop_detected)


class TestWeatherValidationFallback(unittest.TestCase):
    """Test weather API fallback logic."""
    
    def setUp(self):
        self.validator = WeatherValidator()
        # Ensure fallback is active in tests by settings keys
        self.validator.vc_api_key = "test_key_vc"
        self.validator.api_key = "test_key_owm"
    
    @patch('core.weather_validation.requests.get')
    def test_primary_success(self, mock_get):
        """Test primary provider success."""
        # Setup mock for VC
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "days": [{
                "precip": 50.0,
                "tempmin": 10,
                "tempmax": 20,
                "windspeed": 30,
                "conditions": "Rain, Overcast"
            }]
        }
        mock_get.return_value = mock_response
        
        conditions = self.validator._fetch_weather_data(36.0, 10.0, "2025-01-01")
        
        self.assertIsNotNone(conditions)
        self.assertEqual(conditions.rainfall_mm, 50.0)
        # Should have called VC URL
        args, _ = mock_get.call_args
        self.assertIn("visualcrossing", args[0])

    @patch('core.weather_validation.requests.get')
    def test_fallback_to_secondary(self, mock_get):
        """Test fallback when primary fails."""
        # Setup side_effect: first call (VC) raises, second (OWM) returns data
        
        def side_effect(*args, **kwargs):
            if "visualcrossing" in args[0]:
                raise Exception("VC Down")
            elif "openweathermap" in args[0]:
                mock_resp = MagicMock()
                mock_resp.status_code = 200
                mock_resp.json.return_value = {
                    "hourly": [{"temp": 15, "rain": {"1h": 5.0}, "wind_speed": 10}]
                }
                return mock_resp
            return MagicMock()

        mock_get.side_effect = side_effect
        
        conditions = self.validator._fetch_weather_data(36.0, 10.0, "2025-01-01")
        
        self.assertIsNotNone(conditions)
        # OWM logic normalizes this rain
        self.assertEqual(conditions.rainfall_mm, 5.0) 

    @patch('core.weather_validation.requests.get')
    def test_all_providers_fail(self, mock_get):
        """Test failure of all providers."""
        mock_get.side_effect = Exception("All Down")
        
        conditions = self.validator._fetch_weather_data(36.0, 10.0, "2025-01-01")
        
        self.assertIsNone(conditions)
        

class TestWeatherConsistency(unittest.TestCase):
    """Test consistency scoring logic."""
    
    def setUp(self):
        self.validator = WeatherValidator()
        # Mock weather conditions
        self.hail_weather = WeatherConditions(
            date="2025-01-01",
            rainfall_mm=20, rainfall_assessment="moderate",
            hail_probability=0.8, hail_detected=True,
            temp_min_c=5, temp_max_c=15, temp_avg_c=10,
            frost_detected=False, heat_extreme=False,
            wind_speed_kmh=20, wind_gust_kmh=30, storm_conditions=False,
            drought_index=0, days_without_rain=0
        )
        
        self.drought_weather = WeatherConditions(
            date="2025-07-01",
            rainfall_mm=0, rainfall_assessment="none",
            hail_probability=0, hail_detected=False,
            temp_min_c=25, temp_max_c=40, temp_avg_c=32,
            frost_detected=False, heat_extreme=True,
            wind_speed_kmh=10, wind_gust_kmh=15, storm_conditions=False,
            drought_index=0.9, days_without_rain=45
        )

    def test_hail_consistency(self):
        """Test hail claim with hail weather."""
        result = self.validator._assess_consistency("hail", self.hail_weather)
        self.assertTrue(result.is_consistent)
        self.assertGreater(result.consistency_score, 0.8)

    def test_hail_inconsistency(self):
        """Test hail claim with drought weather."""
        result = self.validator._assess_consistency("hail", self.drought_weather)
        self.assertFalse(result.is_consistent)
        self.assertLess(result.consistency_score, 0.3)
        self.assertIn("NO_HAIL_CONDITIONS", result.inconsistency_flags)


class TestFeedbackRewards(unittest.TestCase):
    """Test Reinforcement Learning reward computation."""
    
    def setUp(self):
        # We only need the _compute_reward method which is stateless
        # But we need to instantiate the class.
        # We can bypass DB init by mocking it if necessary, but the class 
        # initializes DB in __init__. We should pass a test DB path.
        
        self.test_db_path = Path("test_feedback.db")
        self.db = FeedbackDatabase(self.test_db_path)
    
    def tearDown(self):
        # Clean up
        import gc
        gc.collect() # Ensure connection closed
        if self.test_db_path.exists():
            try:
                self.test_db_path.unlink()
            except OSError:
                pass
    
    def test_true_positive(self):
        """AI suspected fraud + Expert confirmed fraud => High Reward."""
        feedback = {
            "ai_suspected_fraud": 1,
            "expert_verdict": "fraud"
        }
        reward, r_type = self.db._compute_reward(feedback)
        self.assertEqual(reward, 1.0)
        self.assertEqual(r_type, "true_positive")
        
    def test_false_positive(self):
        """AI suspected fraud + Expert said NO fraud => Penalty."""
        feedback = {
            "ai_suspected_fraud": 1,
            "expert_verdict": "no_fraud"
        }
        reward, r_type = self.db._compute_reward(feedback)
        self.assertEqual(reward, -0.5)
        self.assertEqual(r_type, "false_positive")
    
    def test_false_negative(self):
        """AI missed fraud (said NO) + Expert found fraud => Large Penalty."""
        feedback = {
            "ai_suspected_fraud": 0,
            "expert_verdict": "fraud"
        }
        reward, r_type = self.db._compute_reward(feedback)
        self.assertEqual(reward, -1.0)
        self.assertEqual(r_type, "false_negative")


if __name__ == "__main__":
    unittest.main()
