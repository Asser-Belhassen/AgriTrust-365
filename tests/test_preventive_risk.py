"""
Unit Tests for Preventive Risk Module
=====================================
Tests for:
- Weather alerts
- NDVI anomaly detection
- Alert-NDVI linking
- Preparation score calculation
- Performance metrics
"""

import unittest
import sys
import os
from datetime import datetime, timedelta
from pathlib import Path

# Add project root and core to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "core"))

from preventive_risk import (
    PreventiveRiskModule,
    PreventiveRiskDatabase,
    WeatherAlert,
    NDVIObservation,
    PreparationScore,
    AlertPerformanceMetrics,
    NDVIAnomalyScorer,
    PreparationScoreCalculator,
    AlertNDVILinker,
    WeatherAlertService,
    AlertPerformanceAnalyzer,
    EventType,
    RiskLevel,
    AlertChannel
)


class TestWeatherAlert(unittest.TestCase):
    """Test WeatherAlert dataclass."""
    
    def test_create_alert(self):
        """Test alert creation."""
        alert = WeatherAlert(
            alert_id="TEST-001",
            parcel_id="PARCEL-001",
            farmer_id="FARMER-001",
            event_type=EventType.HAIL,
            risk_level=RiskLevel.HIGH,
            forecast_time=datetime.now() + timedelta(hours=48),
            sent_time=datetime.now(),
            channel=AlertChannel.SMS
        )
        
        self.assertEqual(alert.alert_id, "TEST-001")
        self.assertEqual(alert.event_type, EventType.HAIL)
        self.assertEqual(alert.risk_level, RiskLevel.HIGH)
        self.assertFalse(alert.validated)
    
    def test_anticipation_hours(self):
        """Test anticipation time calculation."""
        now = datetime.now()
        alert = WeatherAlert(
            alert_id="TEST-002",
            parcel_id="PARCEL-001",
            farmer_id="FARMER-001",
            event_type=EventType.FROST,
            risk_level=RiskLevel.MODERATE,
            forecast_time=now + timedelta(hours=36),
            sent_time=now,
            channel=AlertChannel.DASHBOARD
        )
        
        self.assertAlmostEqual(alert.anticipation_hours(), 36, delta=0.1)
    
    def test_to_dict(self):
        """Test serialization."""
        alert = WeatherAlert(
            alert_id="TEST-003",
            parcel_id="PARCEL-001",
            farmer_id="FARMER-001",
            event_type=EventType.STORM,
            risk_level=RiskLevel.CRITICAL,
            forecast_time=datetime.now() + timedelta(hours=24),
            sent_time=datetime.now(),
            channel=AlertChannel.SMS,
            region="Sfax",
            crop_type="Olives"
        )
        
        d = alert.to_dict()
        
        self.assertEqual(d["alert_id"], "TEST-003")
        self.assertEqual(d["event_type"], "storm")
        self.assertEqual(d["risk_level"], "critical")
        self.assertEqual(d["region"], "Sfax")


class TestNDVIAnomalyScorer(unittest.TestCase):
    """Test NDVI anomaly detection."""
    
    def setUp(self):
        self.scorer = NDVIAnomalyScorer()
    
    def test_sudden_drop_detection(self):
        """Test detection of sudden NDVI drop."""
        ndvi_before = [0.72, 0.73, 0.71, 0.74]  # Healthy
        ndvi_after = [0.50, 0.48, 0.52, 0.51]   # Significant drop
        
        observation = self.scorer.analyze_post_event(
            ndvi_before, ndvi_after,
            datetime.now(), EventType.HAIL
        )
        
        self.assertTrue(observation.impact_confirmed)
        self.assertGreater(observation.ndvi_drop_percent, 20)
        self.assertIn("sudden_drop", observation.anomaly_type)
    
    def test_no_impact(self):
        """Test when no significant impact is detected."""
        ndvi_before = [0.65, 0.66, 0.64, 0.65]
        ndvi_after = [0.63, 0.64, 0.65, 0.64]   # Minimal change
        
        observation = self.scorer.analyze_post_event(
            ndvi_before, ndvi_after,
            datetime.now(), EventType.STORM
        )
        
        self.assertFalse(observation.impact_confirmed)
        self.assertLess(observation.ndvi_drop_percent, 10)
    
    def test_fast_recovery_detection(self):
        """Test detection of suspiciously fast recovery."""
        ndvi_before = [0.70, 0.71, 0.69, 0.70]
        # Recovery is too fast (0.40 -> 0.65 in few readings)
        ndvi_after = [0.40, 0.50, 0.58, 0.65, 0.68, 0.70]
        
        observation = self.scorer.analyze_post_event(
            ndvi_before, ndvi_after,
            datetime.now(), EventType.HAIL
        )
        
        # Should flag as anomaly
        self.assertTrue(observation.anomaly_detected)
    
    def test_severity_calculation(self):
        """Test impact severity calculation."""
        ndvi_before = [0.75, 0.76, 0.74, 0.75]
        ndvi_after = [0.45, 0.43, 0.44, 0.46]  # 40% drop
        
        observation = self.scorer.analyze_post_event(
            ndvi_before, ndvi_after,
            datetime.now(), EventType.HAIL
        )
        
        # High drop should result in high severity
        self.assertGreater(observation.impact_severity, 0.7)
    
    def test_explanation_generated(self):
        """Test that explanation is always generated."""
        observation = self.scorer.analyze_post_event(
            [0.70, 0.71], [0.50, 0.51],
            datetime.now(), EventType.FROST
        )
        
        self.assertIsNotNone(observation.explanation)
        self.assertGreater(len(observation.explanation), 20)


class TestPreparationScoreCalculator(unittest.TestCase):
    """Test preparation score calculation."""
    
    def setUp(self):
        self.calculator = PreparationScoreCalculator()
    
    def test_excellent_score(self):
        """Test excellent score conditions."""
        score = self.calculator.calculate(
            farmer_id="F001",
            parcel_id="P001",
            event_type="hail",
            event_date=datetime.now(),
            alert_received=True,
            anticipation_hours=48,
            impact_severity=0.3  # Low severity = good preparation
        )
        
        self.assertGreaterEqual(score.score, 85)
        self.assertEqual(score.score_category, "excellent")
    
    def test_good_score(self):
        """Test good score conditions."""
        score = self.calculator.calculate(
            farmer_id="F002",
            parcel_id="P002",
            event_type="storm",
            event_date=datetime.now(),
            alert_received=True,
            anticipation_hours=12,  # Reduced from 24h to get lower score
            impact_severity=0.5
        )
        # Base 50 + Alert 20 + Anticipation 10 = 80 (<85)
        self.assertGreaterEqual(score.score, 70)
        self.assertLess(score.score, 85)
        self.assertEqual(score.score_category, "good")
    
    def test_no_alert_score(self):
        """Test score when no alert was received."""
        score = self.calculator.calculate(
            farmer_id="F003",
            parcel_id="P003",
            event_type="frost",
            event_date=datetime.now(),
            alert_received=False,
            anticipation_hours=0,
            impact_severity=0.7
        )
        
        # Base score only
        self.assertEqual(score.score, 50)
        self.assertEqual(score.score_category, "moderate")
    
    def test_disclaimer_included(self):
        """Test that disclaimer is always in explanation."""
        score = self.calculator.calculate(
            farmer_id="F004",
            parcel_id="P004",
            event_type="heat",
            event_date=datetime.now(),
            alert_received=True,
            anticipation_hours=12,
            impact_severity=0.5
        )
        
        self.assertIn("informatif", score.explanation.lower())
        self.assertIn("indemnisation", score.explanation.lower())
    
    def test_score_bounds(self):
        """Test that score is always between 0 and 100."""
        # Test extreme case
        score = self.calculator.calculate(
            farmer_id="F005",
            parcel_id="P005",
            event_type="flood",
            event_date=datetime.now(),
            alert_received=True,
            anticipation_hours=100,
            impact_severity=0.0
        )
        
        self.assertLessEqual(score.score, 100)
        self.assertGreaterEqual(score.score, 0)


class TestPreventiveRiskModule(unittest.TestCase):
    """Integration tests for the main module."""
    
    @classmethod
    def setUpClass(cls):
        """Create test database."""
        cls.test_db_path = Path(__file__).parent / "test_preventive_risk.db"
        # Ensure clean state
        if cls.test_db_path.exists():
            try:
                cls.test_db_path.unlink()
            except OSError:
                pass
        
        cls.module = PreventiveRiskModule()
        # Override DB path for testing
        cls.module.db.db_path = cls.test_db_path
        cls.module.db._init_db()
    
    @classmethod
    def tearDownClass(cls):
        """Clean up test database."""
        # Force garbage collection to close DB connections
        import gc
        gc.collect()
        
        if cls.test_db_path.exists():
            try:
                cls.test_db_path.unlink()
            except OSError:
                print("Warning: Could not delete test db (locked)")
    
    def test_send_weather_alert(self):
        """Test sending a weather alert."""
        alert = self.module.send_weather_alert(
            parcel_id="TEST-PARCEL",
            farmer_id="TEST-FARMER",
            event_type="hail",
            risk_level="high",
            forecast_time=datetime.now() + timedelta(hours=24),
            region="Sfax",
            crop_type="Olives"
        )
        
        self.assertIsNotNone(alert.alert_id)
        self.assertTrue(alert.alert_id.startswith("ALT-"))
        self.assertEqual(alert.event_type, EventType.HAIL)
    
    def test_full_workflow(self):
        """Test complete alert -> validation -> score workflow."""
        # Step 1: Send alert
        alert = self.module.send_weather_alert(
            parcel_id="WORKFLOW-PARCEL",
            farmer_id="WORKFLOW-FARMER",
            event_type="frost",
            risk_level="moderate",
            forecast_time=datetime.now() + timedelta(hours=36),
            region="Kasserine"
        )
        
        # Step 2: Validate with NDVI
        ndvi_before = [0.68, 0.69, 0.67, 0.70]
        ndvi_after = [0.50, 0.48, 0.52, 0.54, 0.55]
        
        updated_alert, observation, score = self.module.validate_alert_with_ndvi(
            alert.alert_id, ndvi_before, ndvi_after
        )
        
        # Step 3: Verify results
        self.assertTrue(updated_alert.validated)
        self.assertIsNotNone(observation.observation_id)
        self.assertIsNotNone(score.score)
        self.assertGreater(score.score, 0)
    
    def test_farmer_dashboard_data(self):
        """Test getting farmer dashboard data."""
        # First create some data
        self.module.send_weather_alert(
            parcel_id="DASH-PARCEL",
            farmer_id="DASH-FARMER",
            event_type="storm",
            risk_level="high",
            forecast_time=datetime.now() + timedelta(hours=12)
        )
        
        data = self.module.get_farmer_dashboard_data("DASH-FARMER")
        
        self.assertIn("farmer_id", data)
        self.assertIn("recent_alerts", data)
        self.assertIn("average_preparation_score", data)


class TestWeatherForecastService(unittest.TestCase):
    """Test weather forecast integration."""
    
    def test_simulation_fallback(self):
        """Test that simulation works when no API configured."""
        from core.weather_forecast import get_weather_service
        
        service = get_weather_service()
        forecast = service.get_forecast(34.7, 10.8, "Sfax")
        
        self.assertIsNotNone(forecast)
        self.assertEqual(forecast.location_name, "Sfax")
        self.assertIsNotNone(forecast.temperature_c)
    
    def test_risk_detection(self):
        """Test that risks can be detected from forecast."""
        from core.weather_forecast import TunisiaWeatherSimulator
        
        simulator = TunisiaWeatherSimulator()
        forecast = simulator.get_forecast(36.8, 10.2, "Tunis")
        
        # Forecast should have weather data
        self.assertIsNotNone(forecast.temperature_c)
        self.assertIsNotNone(forecast.humidity_percent)
        # Risks list should exist (may be empty)
        self.assertIsInstance(forecast.risks, list)


class TestAlertPerformanceMetrics(unittest.TestCase):
    """Test performance analytics."""
    
    def test_compute_rates(self):
        """Test rate computation."""
        metrics = AlertPerformanceMetrics(
            alerts_sent=100,
            alerts_with_real_impact=75,
            alerts_false_positive=25,
            events_missed=10
        )
        
        metrics.compute_rates()
        
        self.assertEqual(metrics.precision, 0.75)
        self.assertEqual(metrics.false_alert_rate, 0.25)
        self.assertAlmostEqual(metrics.missed_event_rate, 10/85, places=2)
    
    def test_zero_division_protection(self):
        """Test that zero division is handled."""
        metrics = AlertPerformanceMetrics(
            alerts_sent=0,
            alerts_with_real_impact=0,
            alerts_false_positive=0,
            events_missed=0
        )
        
        metrics.compute_rates()  # Should not raise
        
        self.assertEqual(metrics.precision, 0.0)
        self.assertEqual(metrics.false_alert_rate, 0.0)


class TestDatabase(unittest.TestCase):
    """Test database operations."""
    
    def setUp(self):
        self.test_db_path = Path(__file__).parent / "test_db_ops.db"
        self.db = PreventiveRiskDatabase(self.test_db_path)
    
    def tearDown(self):
        # Force garbage collection
        import gc
        gc.collect()
        
        if self.test_db_path.exists():
            try:
                self.test_db_path.unlink()
            except OSError:
                print("Warning: Could not delete test db (locked)")
    
    def test_save_and_retrieve_alert(self):
        """Test saving and retrieving alerts."""
        alert = WeatherAlert(
            alert_id="DB-TEST-001",
            parcel_id="P001",
            farmer_id="F001",
            event_type=EventType.HAIL,
            risk_level=RiskLevel.HIGH,
            forecast_time=datetime.now() + timedelta(hours=24),
            sent_time=datetime.now(),
            channel=AlertChannel.SMS,
            region="Test Region"
        )
        
        self.db.save_alert(alert)
        
        retrieved = self.db.get_alert("DB-TEST-001")
        
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.alert_id, "DB-TEST-001")
        self.assertEqual(retrieved.event_type, EventType.HAIL)
        self.assertEqual(retrieved.region, "Test Region")
    
    def test_get_farmer_alerts(self):
        """Test retrieving alerts for a specific farmer."""
        # Create multiple alerts
        for i in range(5):
            alert = WeatherAlert(
                alert_id=f"FARMER-ALERT-{i}",
                parcel_id=f"P{i}",
                farmer_id="MULTI-FARMER",
                event_type=EventType.STORM,
                risk_level=RiskLevel.MODERATE,
                forecast_time=datetime.now() + timedelta(hours=24),
                sent_time=datetime.now(),
                channel=AlertChannel.DASHBOARD
            )
            self.db.save_alert(alert)
        
        alerts = self.db.get_alerts_for_farmer("MULTI-FARMER")
        
        self.assertEqual(len(alerts), 5)


if __name__ == "__main__":
    print("=" * 60)
    print("🧪 PREVENTIVE RISK MODULE - UNIT TESTS")
    print("=" * 60)
    
    # Run tests
    unittest.main(verbosity=2)
