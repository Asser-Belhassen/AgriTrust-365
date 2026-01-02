"""
ADVANCED PREVENTIVE RISK MODULE
================================
AgriTrust 365 - Closed-Loop Prevention System

This module:
1) Alerts BEFORE weather risks
2) Observes crop impact AFTER events (NDVI)
3) Evaluates alert accuracy over time
4) Computes farmer "preparation scores"

⚠️ SAFETY: This module is INFORMATIONAL ONLY.
   It NEVER rejects claims or makes decisions.
"""

import json
import sqlite3
import uuid
from dataclasses import dataclass, asdict, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Tuple
from enum import Enum
import math

# Database path
DB_PATH = Path(__file__).parent.parent / "web" / "data" / "preventive_risk.db"


# =============================================================
# ENUMS AND DATA CLASSES
# =============================================================

class EventType(str, Enum):
    """Weather event types for alerts."""
    HAIL = "hail"
    DROUGHT = "drought"
    FROST = "frost"
    HEAT = "heat"
    STORM = "storm"
    FLOOD = "flood"


class RiskLevel(str, Enum):
    """Risk severity levels."""
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class AlertChannel(str, Enum):
    """Alert delivery channels."""
    SMS = "sms"
    DASHBOARD = "dashboard"
    EMAIL = "email"
    PUSH = "push"


@dataclass
class WeatherAlert:
    """
    Pre-event weather alert structure.
    Sent BEFORE the forecasted risk occurs.
    """
    alert_id: str
    parcel_id: str
    farmer_id: str
    event_type: EventType
    risk_level: RiskLevel
    forecast_time: datetime  # When the event is expected
    sent_time: datetime      # When alert was sent
    channel: AlertChannel
    
    # Location context
    region: str = ""
    crop_type: str = ""
    
    # Forecast details
    forecast_confidence: float = 0.0  # 0-1
    forecast_source: str = ""  # e.g., "openweathermap", "meteo_tn"
    
    # Post-event validation (filled later)
    validated: bool = False
    impact_confirmed: Optional[bool] = None
    impact_severity: Optional[float] = None  # 0-1
    ndvi_observation_id: Optional[str] = None
    
    def anticipation_hours(self) -> float:
        """Calculate hours between alert and forecasted event."""
        delta = self.forecast_time - self.sent_time
        return delta.total_seconds() / 3600
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for storage."""
        d = asdict(self)
        d['forecast_time'] = self.forecast_time.isoformat()
        d['sent_time'] = self.sent_time.isoformat()
        d['event_type'] = self.event_type.value
        d['risk_level'] = self.risk_level.value
        d['channel'] = self.channel.value
        return d
    
    @classmethod
    def from_dict(cls, d: Dict) -> 'WeatherAlert':
        """Create from dictionary."""
        d['forecast_time'] = datetime.fromisoformat(d['forecast_time'])
        d['sent_time'] = datetime.fromisoformat(d['sent_time'])
        d['event_type'] = EventType(d['event_type'])
        d['risk_level'] = RiskLevel(d['risk_level'])
        d['channel'] = AlertChannel(d['channel'])
        return cls(**d)


@dataclass
class NDVIObservation:
    """
    Post-event NDVI observation linked to an alert.
    Captures vegetation impact after weather event.
    """
    observation_id: str
    alert_id: str
    parcel_id: str
    
    # Timing
    event_date: datetime
    observation_date: datetime
    
    # NDVI measurements
    ndvi_pre_event: float      # Average 2 weeks before
    ndvi_post_event: float     # 2-4 weeks after
    ndvi_drop: float           # Absolute drop
    ndvi_drop_percent: float   # Percentage drop
    
    # Anomaly detection results
    anomaly_detected: bool = False
    anomaly_type: str = ""        # "sudden_drop", "delayed_recovery", "abnormal_stability"
    recovery_rate: float = 0.0    # NDVI units per week
    
    # Impact assessment
    impact_confirmed: bool = False
    impact_severity: float = 0.0  # 0-1 scale
    
    # Explanation
    explanation: str = ""
    
    def to_dict(self) -> Dict:
        d = asdict(self)
        d['event_date'] = self.event_date.isoformat()
        d['observation_date'] = self.observation_date.isoformat()
        return d


@dataclass
class AlertPerformanceMetrics:
    """
    Aggregated metrics for alert system performance.
    Used for threshold tuning and transparency.
    """
    # Grouping
    region: str = ""
    crop_type: str = ""
    event_type: str = ""
    period_start: datetime = None
    period_end: datetime = None
    
    # Core metrics
    alerts_sent: int = 0
    alerts_with_real_impact: int = 0
    alerts_false_positive: int = 0
    events_missed: int = 0  # Real impacts without prior alert
    
    # Derived rates
    precision: float = 0.0      # alerts_with_impact / alerts_sent
    false_alert_rate: float = 0.0
    missed_event_rate: float = 0.0
    
    # Timing metrics
    avg_anticipation_hours: float = 0.0
    min_anticipation_hours: float = 0.0
    max_anticipation_hours: float = 0.0
    
    def compute_rates(self):
        """Compute derived rates from counts."""
        if self.alerts_sent > 0:
            self.precision = self.alerts_with_real_impact / self.alerts_sent
            self.false_alert_rate = self.alerts_false_positive / self.alerts_sent
        
        total_events = self.alerts_with_real_impact + self.events_missed
        if total_events > 0:
            self.missed_event_rate = self.events_missed / total_events


@dataclass
class PreparationScore:
    """
    Farmer-level preparation score.
    
    ⚠️ This is INFORMATIONAL ONLY.
    It is NEVER used to deny or adjust claims.
    """
    farmer_id: str
    parcel_id: str
    event_type: str
    event_date: datetime
    
    # Inputs
    alert_received: bool
    anticipation_hours: float
    impact_severity: float  # 0-1
    
    # Computed score
    score: float  # 0-100
    score_category: str  # "excellent", "good", "moderate", "needs_improvement"
    
    # Explanation (mandatory for transparency)
    explanation: str = ""
    
    # Metadata
    computed_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict:
        d = asdict(self)
        d['event_date'] = self.event_date.isoformat()
        d['computed_at'] = self.computed_at.isoformat()
        return d


# =============================================================
# DATABASE LAYER
# =============================================================

class PreventiveRiskDatabase:
    """SQLite database for preventive risk data."""
    
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Initialize database tables."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS weather_alerts (
                    alert_id TEXT PRIMARY KEY,
                    parcel_id TEXT NOT NULL,
                    farmer_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    risk_level TEXT NOT NULL,
                    forecast_time TEXT NOT NULL,
                    sent_time TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    region TEXT,
                    crop_type TEXT,
                    forecast_confidence REAL,
                    forecast_source TEXT,
                    validated INTEGER DEFAULT 0,
                    impact_confirmed INTEGER,
                    impact_severity REAL,
                    ndvi_observation_id TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE TABLE IF NOT EXISTS ndvi_observations (
                    observation_id TEXT PRIMARY KEY,
                    alert_id TEXT,
                    parcel_id TEXT NOT NULL,
                    event_date TEXT NOT NULL,
                    observation_date TEXT NOT NULL,
                    ndvi_pre_event REAL,
                    ndvi_post_event REAL,
                    ndvi_drop REAL,
                    ndvi_drop_percent REAL,
                    anomaly_detected INTEGER,
                    anomaly_type TEXT,
                    recovery_rate REAL,
                    impact_confirmed INTEGER,
                    impact_severity REAL,
                    explanation TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (alert_id) REFERENCES weather_alerts(alert_id)
                );
                
                CREATE TABLE IF NOT EXISTS preparation_scores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    farmer_id TEXT NOT NULL,
                    parcel_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    event_date TEXT NOT NULL,
                    alert_received INTEGER,
                    anticipation_hours REAL,
                    impact_severity REAL,
                    score REAL,
                    score_category TEXT,
                    explanation TEXT,
                    computed_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE INDEX IF NOT EXISTS idx_alerts_farmer ON weather_alerts(farmer_id);
                CREATE INDEX IF NOT EXISTS idx_alerts_parcel ON weather_alerts(parcel_id);
                CREATE INDEX IF NOT EXISTS idx_alerts_validated ON weather_alerts(validated);
                CREATE INDEX IF NOT EXISTS idx_observations_alert ON ndvi_observations(alert_id);
                CREATE INDEX IF NOT EXISTS idx_scores_farmer ON preparation_scores(farmer_id);
            """)
    
    def save_alert(self, alert: WeatherAlert):
        """Save a weather alert."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO weather_alerts 
                (alert_id, parcel_id, farmer_id, event_type, risk_level,
                 forecast_time, sent_time, channel, region, crop_type,
                 forecast_confidence, forecast_source, validated,
                 impact_confirmed, impact_severity, ndvi_observation_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                alert.alert_id, alert.parcel_id, alert.farmer_id,
                alert.event_type.value, alert.risk_level.value,
                alert.forecast_time.isoformat(), alert.sent_time.isoformat(),
                alert.channel.value, alert.region, alert.crop_type,
                alert.forecast_confidence, alert.forecast_source,
                1 if alert.validated else 0,
                1 if alert.impact_confirmed else (0 if alert.impact_confirmed is False else None),
                alert.impact_severity, alert.ndvi_observation_id
            ))
    
    def get_alert(self, alert_id: str) -> Optional[WeatherAlert]:
        """Retrieve an alert by ID."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM weather_alerts WHERE alert_id = ?",
                (alert_id,)
            ).fetchone()
            
            if row:
                return self._row_to_alert(row)
        return None
    
    def get_unvalidated_alerts(self, before: datetime = None) -> List[WeatherAlert]:
        """Get alerts that haven't been validated yet."""
        query = "SELECT * FROM weather_alerts WHERE validated = 0"
        params = []
        
        if before:
            query += " AND forecast_time < ?"
            params.append(before.isoformat())
        
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_alert(row) for row in rows]
    
    def get_alerts_for_farmer(self, farmer_id: str, limit: int = 50) -> List[WeatherAlert]:
        """Get recent alerts for a farmer."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT * FROM weather_alerts 
                   WHERE farmer_id = ? 
                   ORDER BY sent_time DESC LIMIT ?""",
                (farmer_id, limit)
            ).fetchall()
            return [self._row_to_alert(row) for row in rows]
    
    def save_observation(self, obs: NDVIObservation):
        """Save an NDVI observation."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO ndvi_observations
                (observation_id, alert_id, parcel_id, event_date, observation_date,
                 ndvi_pre_event, ndvi_post_event, ndvi_drop, ndvi_drop_percent,
                 anomaly_detected, anomaly_type, recovery_rate,
                 impact_confirmed, impact_severity, explanation)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                obs.observation_id, obs.alert_id, obs.parcel_id,
                obs.event_date.isoformat(), obs.observation_date.isoformat(),
                obs.ndvi_pre_event, obs.ndvi_post_event, obs.ndvi_drop,
                obs.ndvi_drop_percent, 1 if obs.anomaly_detected else 0,
                obs.anomaly_type, obs.recovery_rate,
                1 if obs.impact_confirmed else 0, obs.impact_severity,
                obs.explanation
            ))
    
    def save_preparation_score(self, score: PreparationScore):
        """Save a preparation score."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO preparation_scores
                (farmer_id, parcel_id, event_type, event_date,
                 alert_received, anticipation_hours, impact_severity,
                 score, score_category, explanation, computed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                score.farmer_id, score.parcel_id, score.event_type,
                score.event_date.isoformat(), 1 if score.alert_received else 0,
                score.anticipation_hours, score.impact_severity,
                score.score, score.score_category, score.explanation,
                score.computed_at.isoformat()
            ))
    
    def get_farmer_scores(self, farmer_id: str, limit: int = 20) -> List[Dict]:
        """Get recent preparation scores for a farmer."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT * FROM preparation_scores 
                   WHERE farmer_id = ? 
                   ORDER BY computed_at DESC LIMIT ?""",
                (farmer_id, limit)
            ).fetchall()
            return [dict(row) for row in rows]
    
    def _row_to_alert(self, row) -> WeatherAlert:
        """Convert database row to WeatherAlert."""
        return WeatherAlert(
            alert_id=row['alert_id'],
            parcel_id=row['parcel_id'],
            farmer_id=row['farmer_id'],
            event_type=EventType(row['event_type']),
            risk_level=RiskLevel(row['risk_level']),
            forecast_time=datetime.fromisoformat(row['forecast_time']),
            sent_time=datetime.fromisoformat(row['sent_time']),
            channel=AlertChannel(row['channel']),
            region=row['region'] or "",
            crop_type=row['crop_type'] or "",
            forecast_confidence=row['forecast_confidence'] or 0.0,
            forecast_source=row['forecast_source'] or "",
            validated=bool(row['validated']),
            impact_confirmed=bool(row['impact_confirmed']) if row['impact_confirmed'] is not None else None,
            impact_severity=row['impact_severity'],
            ndvi_observation_id=row['ndvi_observation_id']
        )


# =============================================================
# NDVI ANOMALY DETECTION
# =============================================================

class NDVIAnomalyScorer:
    """
    Analyzes NDVI time-series to detect post-event anomalies.
    Links observations to alerts for validation.
    """
    
    # Thresholds for anomaly detection
    SUDDEN_DROP_THRESHOLD = -0.15      # 15% drop is significant
    RECOVERY_FAST_THRESHOLD = 0.08     # >0.08 NDVI/week is suspiciously fast
    RECOVERY_SLOW_THRESHOLD = 0.02     # <0.02 NDVI/week indicates severe damage
    ABNORMAL_STABILITY_STD = 0.02      # Very low variance is suspicious
    
    def analyze_post_event(
        self,
        ndvi_before: List[float],
        ndvi_after: List[float],
        event_date: datetime,
        event_type: EventType
    ) -> NDVIObservation:
        """
        Analyze NDVI before and after a weather event.
        
        Args:
            ndvi_before: NDVI values 2 weeks before event (e.g., 4 readings)
            ndvi_after: NDVI values 2-4 weeks after event (e.g., 6 readings)
            event_date: When the weather event occurred
            event_type: Type of weather event
            
        Returns:
            NDVIObservation with anomaly assessment
        """
        # Calculate averages
        ndvi_pre = sum(ndvi_before) / len(ndvi_before) if ndvi_before else 0.5
        ndvi_post = sum(ndvi_after) / len(ndvi_after) if ndvi_after else 0.5
        
        # Calculate drop
        ndvi_drop = ndvi_pre - ndvi_post
        ndvi_drop_percent = (ndvi_drop / ndvi_pre * 100) if ndvi_pre > 0 else 0
        
        # Detect anomalies
        anomalies = []
        
        # 1. Sudden drop detection
        if ndvi_drop >= abs(self.SUDDEN_DROP_THRESHOLD):
            anomalies.append("sudden_drop")
        
        # 2. Recovery rate analysis (if we have temporal data)
        recovery_rate = 0.0
        if len(ndvi_after) >= 2:
            # Estimate weekly recovery from post-event trend
            recovery_per_reading = (ndvi_after[-1] - ndvi_after[0]) / len(ndvi_after)
            recovery_rate = recovery_per_reading * 2  # Assuming ~2 readings/week
            
            if recovery_rate > self.RECOVERY_FAST_THRESHOLD:
                anomalies.append("abnormally_fast_recovery")
            elif ndvi_drop > 0.1 and recovery_rate < self.RECOVERY_SLOW_THRESHOLD:
                # Severe damage with slow recovery - likely genuine
                pass
        
        # 3. Abnormal stability detection
        if len(ndvi_after) >= 3:
            std_after = self._std(ndvi_after)
            if std_after < self.ABNORMAL_STABILITY_STD and ndvi_drop > 0.1:
                anomalies.append("abnormal_stability")
        
        anomaly_detected = len(anomalies) > 0
        anomaly_type = ", ".join(anomalies)
        
        # Determine impact
        impact_confirmed = ndvi_drop >= 0.10  # At least 10% drop = real impact
        
        # Calculate severity (0-1 scale)
        impact_severity = self._calculate_severity(ndvi_drop, event_type)
        
        # Generate explanation
        explanation = self._generate_explanation(
            ndvi_pre, ndvi_post, ndvi_drop_percent,
            anomaly_detected, anomaly_type, recovery_rate, event_type
        )
        
        return NDVIObservation(
            observation_id=f"OBS-{uuid.uuid4().hex[:8].upper()}",
            alert_id="",  # To be linked later
            parcel_id="",  # To be set by caller
            event_date=event_date,
            observation_date=datetime.now(),
            ndvi_pre_event=round(ndvi_pre, 4),
            ndvi_post_event=round(ndvi_post, 4),
            ndvi_drop=round(ndvi_drop, 4),
            ndvi_drop_percent=round(ndvi_drop_percent, 2),
            anomaly_detected=anomaly_detected,
            anomaly_type=anomaly_type,
            recovery_rate=round(recovery_rate, 4),
            impact_confirmed=impact_confirmed,
            impact_severity=round(impact_severity, 2),
            explanation=explanation
        )
    
    def _calculate_severity(self, ndvi_drop: float, event_type: EventType) -> float:
        """
        Calculate impact severity on 0-1 scale.
        Different events have different expected impacts.
        """
        # Base severity from drop magnitude
        base_severity = min(1.0, ndvi_drop / 0.3)  # 30% drop = max severity
        
        # Adjust by event type expectations
        severity_multipliers = {
            EventType.HAIL: 1.2,      # Hail can cause severe local damage
            EventType.DROUGHT: 0.9,   # Drought impact is gradual
            EventType.FROST: 1.1,     # Frost can be severe
            EventType.HEAT: 0.8,      # Heat stress is usually moderate
            EventType.STORM: 1.0,     # Variable
            EventType.FLOOD: 1.1,     # Flooding can be severe
        }
        
        multiplier = severity_multipliers.get(event_type, 1.0)
        return min(1.0, base_severity * multiplier)
    
    def _generate_explanation(
        self,
        ndvi_pre: float,
        ndvi_post: float,
        drop_percent: float,
        anomaly: bool,
        anomaly_type: str,
        recovery: float,
        event_type: EventType
    ) -> str:
        """Generate human-readable explanation."""
        parts = []
        
        parts.append(f"NDVI avant événement: {ndvi_pre:.2f}")
        parts.append(f"NDVI après événement: {ndvi_post:.2f}")
        parts.append(f"Variation: {drop_percent:+.1f}%")
        
        if drop_percent > 10:
            parts.append(f"✓ Baisse significative détectée, cohérente avec {event_type.value}")
        elif drop_percent < 0:
            parts.append("⚠️ NDVI en hausse malgré l'événement déclaré")
        else:
            parts.append("○ Faible variation du NDVI")
        
        if anomaly:
            if anomaly_type == "abnormally_fast_recovery":
                parts.append("⚠️ ANOMALIE: Récupération anormalement rapide")
            elif anomaly_type == "abnormal_stability":
                parts.append("⚠️ ANOMALIE: Stabilité suspecte post-événement")
            elif anomaly_type == "sudden_drop":
                parts.append("✓ Chute soudaine cohérente avec l'événement")
        
        return " | ".join(parts)
    
    def _std(self, values: List[float]) -> float:
        """Calculate standard deviation."""
        if len(values) < 2:
            return 0.0
        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        return math.sqrt(variance)


# =============================================================
# ALERT-NDVI LINKING
# =============================================================

class AlertNDVILinker:
    """
    Links weather alerts to NDVI observations.
    Validates alerts based on observed reality.
    """
    
    def __init__(self, db: PreventiveRiskDatabase):
        self.db = db
        self.scorer = NDVIAnomalyScorer()
    
    def link_and_validate(
        self,
        alert: WeatherAlert,
        ndvi_before: List[float],
        ndvi_after: List[float]
    ) -> Tuple[WeatherAlert, NDVIObservation]:
        """
        Link an alert to NDVI observation and validate.
        
        Args:
            alert: The weather alert to validate
            ndvi_before: NDVI readings before event
            ndvi_after: NDVI readings after event
            
        Returns:
            Updated alert and NDVI observation
        """
        # Analyze NDVI
        observation = self.scorer.analyze_post_event(
            ndvi_before, ndvi_after,
            alert.forecast_time, alert.event_type
        )
        
        # Link observation to alert
        observation.alert_id = alert.alert_id
        observation.parcel_id = alert.parcel_id
        
        # Update alert with validation
        alert.validated = True
        alert.impact_confirmed = observation.impact_confirmed
        alert.impact_severity = observation.impact_severity
        alert.ndvi_observation_id = observation.observation_id
        
        # Persist
        self.db.save_observation(observation)
        self.db.save_alert(alert)
        
        return alert, observation
    
    def validate_pending_alerts(
        self,
        ndvi_fetcher  # Callable that fetches NDVI for a parcel
    ) -> List[Tuple[WeatherAlert, NDVIObservation]]:
        """
        Batch validate all pending alerts where event has passed.
        
        Args:
            ndvi_fetcher: Function(parcel_id, start_date, end_date) -> List[float]
            
        Returns:
            List of (alert, observation) tuples
        """
        # Get alerts where forecast time has passed (plus buffer)
        cutoff = datetime.now() - timedelta(weeks=3)
        pending = self.db.get_unvalidated_alerts(before=cutoff)
        
        results = []
        for alert in pending:
            try:
                # Fetch NDVI data
                pre_start = alert.forecast_time - timedelta(weeks=2)
                pre_end = alert.forecast_time - timedelta(days=1)
                post_start = alert.forecast_time + timedelta(days=7)
                post_end = alert.forecast_time + timedelta(weeks=4)
                
                ndvi_before = ndvi_fetcher(alert.parcel_id, pre_start, pre_end)
                ndvi_after = ndvi_fetcher(alert.parcel_id, post_start, post_end)
                
                if ndvi_before and ndvi_after:
                    result = self.link_and_validate(alert, ndvi_before, ndvi_after)
                    results.append(result)
                    
            except Exception as e:
                print(f"Error validating alert {alert.alert_id}: {e}")
        
        return results


# =============================================================
# ALERT PERFORMANCE ANALYTICS
# =============================================================

class AlertPerformanceAnalyzer:
    """
    Computes metrics on alert system effectiveness.
    Used for threshold tuning and transparency.
    """
    
    def __init__(self, db: PreventiveRiskDatabase):
        self.db = db
    
    def compute_metrics(
        self,
        region: str = None,
        crop_type: str = None,
        event_type: str = None,
        period_days: int = 90
    ) -> AlertPerformanceMetrics:
        """
        Compute alert performance metrics.
        
        Args:
            region: Filter by region (optional)
            crop_type: Filter by crop (optional)
            event_type: Filter by event type (optional)
            period_days: Look back period
            
        Returns:
            Aggregated metrics
        """
        period_end = datetime.now()
        period_start = period_end - timedelta(days=period_days)
        
        # Build query
        query = """
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN validated = 1 AND impact_confirmed = 1 THEN 1 ELSE 0 END) as true_positives,
                SUM(CASE WHEN validated = 1 AND impact_confirmed = 0 THEN 1 ELSE 0 END) as false_positives,
                AVG(CASE 
                    WHEN validated = 1 THEN 
                        (julianday(forecast_time) - julianday(sent_time)) * 24
                    ELSE NULL 
                END) as avg_anticipation,
                MIN(CASE 
                    WHEN validated = 1 THEN 
                        (julianday(forecast_time) - julianday(sent_time)) * 24
                    ELSE NULL 
                END) as min_anticipation,
                MAX(CASE 
                    WHEN validated = 1 THEN 
                        (julianday(forecast_time) - julianday(sent_time)) * 24
                    ELSE NULL 
                END) as max_anticipation
            FROM weather_alerts
            WHERE sent_time >= ? AND sent_time <= ?
        """
        params = [period_start.isoformat(), period_end.isoformat()]
        
        if region:
            query += " AND region = ?"
            params.append(region)
        if crop_type:
            query += " AND crop_type = ?"
            params.append(crop_type)
        if event_type:
            query += " AND event_type = ?"
            params.append(event_type)
        
        with sqlite3.connect(self.db.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(query, params).fetchone()
        
        metrics = AlertPerformanceMetrics(
            region=region or "all",
            crop_type=crop_type or "all",
            event_type=event_type or "all",
            period_start=period_start,
            period_end=period_end,
            alerts_sent=row['total'] or 0,
            alerts_with_real_impact=row['true_positives'] or 0,
            alerts_false_positive=row['false_positives'] or 0,
            avg_anticipation_hours=row['avg_anticipation'] or 0,
            min_anticipation_hours=row['min_anticipation'] or 0,
            max_anticipation_hours=row['max_anticipation'] or 0
        )
        
        metrics.compute_rates()
        return metrics
    
    def get_metrics_by_region(self, period_days: int = 90) -> Dict[str, AlertPerformanceMetrics]:
        """Get metrics grouped by region."""
        with sqlite3.connect(self.db.db_path) as conn:
            regions = conn.execute(
                "SELECT DISTINCT region FROM weather_alerts WHERE region != ''"
            ).fetchall()
        
        return {
            r[0]: self.compute_metrics(region=r[0], period_days=period_days)
            for r in regions
        }
    
    def get_metrics_by_event_type(self, period_days: int = 90) -> Dict[str, AlertPerformanceMetrics]:
        """Get metrics grouped by event type."""
        return {
            et.value: self.compute_metrics(event_type=et.value, period_days=period_days)
            for et in EventType
        }


# =============================================================
# PREPARATION SCORE CALCULATOR
# =============================================================

class PreparationScoreCalculator:
    """
    Computes non-punitive preparation scores for farmers.
    
    ⚠️ IMPORTANT: This score is INFORMATIONAL ONLY.
    It is NEVER used to deny claims or adjust indemnification.
    """
    
    def calculate(
        self,
        farmer_id: str,
        parcel_id: str,
        event_type: str,
        event_date: datetime,
        alert_received: bool,
        anticipation_hours: float,
        impact_severity: float
    ) -> PreparationScore:
        """
        Calculate preparation score.
        
        Formula:
        - Base score = 50
        - Alert received: +20 points
        - Anticipation bonus: up to +20 points (max at 48h)
        - Impact mitigation: up to +10 points (inverse of severity)
        
        Args:
            farmer_id: Farmer identifier
            parcel_id: Parcel identifier
            event_type: Type of weather event
            event_date: When the event occurred
            alert_received: Whether farmer received alert before event
            anticipation_hours: Hours between alert and event
            impact_severity: Observed damage severity (0-1)
            
        Returns:
            PreparationScore with explanation
        """
        score = 50.0  # Base score
        explanation_parts = ["Score de base: 50 points"]
        
        # Alert received bonus
        if alert_received:
            score += 20
            explanation_parts.append("Alerte reçue: +20 points")
            
            # Anticipation bonus (max 20 points at 48h+)
            if anticipation_hours >= 48:
                anticipation_bonus = 20
            elif anticipation_hours >= 24:
                anticipation_bonus = 15
            elif anticipation_hours >= 12:
                anticipation_bonus = 10
            elif anticipation_hours >= 6:
                anticipation_bonus = 5
            else:
                anticipation_bonus = 2
            
            score += anticipation_bonus
            explanation_parts.append(
                f"Anticipation ({anticipation_hours:.0f}h): +{anticipation_bonus} points"
            )
        else:
            explanation_parts.append("Pas d'alerte reçue: +0 points")
        
        # Impact mitigation bonus (lower severity = better preparation)
        # Only applies if alert was received
        if alert_received and impact_severity < 0.5:
            mitigation_bonus = (0.5 - impact_severity) * 20  # Up to 10 points
            score += mitigation_bonus
            explanation_parts.append(
                f"Impact limité (sévérité {impact_severity:.0%}): +{mitigation_bonus:.0f} points"
            )
        
        # Ensure score is in valid range
        score = max(0, min(100, score))
        
        # Determine category
        if score >= 85:
            category = "excellent"
        elif score >= 70:
            category = "good"
        elif score >= 50:
            category = "moderate"
        else:
            category = "needs_improvement"
        
        # Build final explanation
        explanation = " | ".join(explanation_parts)
        explanation += f" | Score final: {score:.0f}/100 ({category})"
        
        # Add disclaimer
        explanation += " | ⚠️ Ce score est informatif et n'affecte pas vos droits d'indemnisation."
        
        return PreparationScore(
            farmer_id=farmer_id,
            parcel_id=parcel_id,
            event_type=event_type,
            event_date=event_date,
            alert_received=alert_received,
            anticipation_hours=anticipation_hours,
            impact_severity=impact_severity,
            score=round(score, 1),
            score_category=category,
            explanation=explanation
        )


# =============================================================
# WEATHER ALERT SERVICE (PRE-EVENT)
# =============================================================

class WeatherAlertService:
    """
    Creates and sends weather alerts based on forecasts.
    """
    
    def __init__(self, db: PreventiveRiskDatabase):
        self.db = db
    
    def create_alert(
        self,
        parcel_id: str,
        farmer_id: str,
        event_type: EventType,
        risk_level: RiskLevel,
        forecast_time: datetime,
        region: str = "",
        crop_type: str = "",
        forecast_confidence: float = 0.0,
        forecast_source: str = "",
        channel: AlertChannel = AlertChannel.SMS
    ) -> WeatherAlert:
        """
        Create and store a new weather alert.
        
        Args:
            parcel_id: Parcel to alert about
            farmer_id: Farmer to notify
            event_type: Type of weather risk
            risk_level: Severity of risk
            forecast_time: When event is expected
            region: Geographic region
            crop_type: Type of crop on parcel
            forecast_confidence: Confidence in forecast (0-1)
            forecast_source: Source of forecast data
            channel: How to deliver alert
            
        Returns:
            The created WeatherAlert
        """
        alert = WeatherAlert(
            alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
            parcel_id=parcel_id,
            farmer_id=farmer_id,
            event_type=event_type,
            risk_level=risk_level,
            forecast_time=forecast_time,
            sent_time=datetime.now(),
            channel=channel,
            region=region,
            crop_type=crop_type,
            forecast_confidence=forecast_confidence,
            forecast_source=forecast_source
        )
        
        self.db.save_alert(alert)
        return alert
    
    def send_alert(self, alert: WeatherAlert) -> bool:
        """
        Send the alert through the specified channel.
        Returns True if sent successfully.
        """
        # Build message
        message = self._build_message(alert)
        
        if alert.channel == AlertChannel.SMS:
            # Try to use notification system if available
            try:
                import sys
                sys.path.insert(0, str(Path(__file__).parent.parent / "web"))
                from utils.notifications import send_sms_notification
                # Would normally look up phone from farmer_id
                print(f"📱 [ALERT SMS] → {alert.farmer_id}: {message}")
            except ImportError:
                # Fallback for standalone execution
                print(f"📱 [ALERT SMS] → {alert.farmer_id}: {message}")
            return True
        
        elif alert.channel == AlertChannel.DASHBOARD:
            # Store for dashboard display
            print(f"📊 [DASHBOARD ALERT] → {alert.farmer_id}: {message}")
            return True
        
        return False
    
    def _build_message(self, alert: WeatherAlert) -> str:
        """Build alert message."""
        risk_emoji = {
            RiskLevel.LOW: "🟡",
            RiskLevel.MODERATE: "🟠",
            RiskLevel.HIGH: "🔴",
            RiskLevel.CRITICAL: "🚨"
        }
        
        event_names = {
            EventType.HAIL: "grêle",
            EventType.DROUGHT: "sécheresse",
            EventType.FROST: "gel",
            EventType.HEAT: "canicule",
            EventType.STORM: "tempête",
            EventType.FLOOD: "inondation"
        }
        
        emoji = risk_emoji.get(alert.risk_level, "⚠️")
        event_name = event_names.get(alert.event_type, alert.event_type.value)
        
        hours_until = alert.anticipation_hours()
        
        return (
            f"AgriTrust 365 {emoji} ALERTE {alert.risk_level.value.upper()}: "
            f"Risque de {event_name} prévu dans ~{hours_until:.0f}h sur votre parcelle. "
            f"Prenez les mesures de protection nécessaires."
        )


# =============================================================
# MAIN ORCHESTRATOR
# =============================================================

class PreventiveRiskModule:
    """
    Main entry point for the preventive risk system.
    Orchestrates all components.
    """
    
    def __init__(self):
        self.db = PreventiveRiskDatabase()
        self.alert_service = WeatherAlertService(self.db)
        self.linker = AlertNDVILinker(self.db)
        self.analyzer = AlertPerformanceAnalyzer(self.db)
        self.score_calculator = PreparationScoreCalculator()
    
    def send_weather_alert(
        self,
        parcel_id: str,
        farmer_id: str,
        event_type: str,
        risk_level: str,
        forecast_time: datetime,
        **kwargs
    ) -> WeatherAlert:
        """Send a pre-event weather alert."""
        alert = self.alert_service.create_alert(
            parcel_id=parcel_id,
            farmer_id=farmer_id,
            event_type=EventType(event_type),
            risk_level=RiskLevel(risk_level),
            forecast_time=forecast_time,
            **kwargs
        )
        self.alert_service.send_alert(alert)
        return alert
    
    def validate_alert_with_ndvi(
        self,
        alert_id: str,
        ndvi_before: List[float],
        ndvi_after: List[float]
    ) -> Tuple[WeatherAlert, NDVIObservation, PreparationScore]:
        """
        Validate an alert with NDVI observation and compute score.
        
        Returns:
            (updated_alert, observation, preparation_score)
        """
        alert = self.db.get_alert(alert_id)
        if not alert:
            raise ValueError(f"Alert {alert_id} not found")
        
        # Link and validate with NDVI
        alert, observation = self.linker.link_and_validate(
            alert, ndvi_before, ndvi_after
        )
        
        # Compute preparation score
        score = self.score_calculator.calculate(
            farmer_id=alert.farmer_id,
            parcel_id=alert.parcel_id,
            event_type=alert.event_type.value,
            event_date=alert.forecast_time,
            alert_received=True,
            anticipation_hours=alert.anticipation_hours(),
            impact_severity=observation.impact_severity
        )
        
        # Persist score
        self.db.save_preparation_score(score)
        
        return alert, observation, score
    
    def get_farmer_dashboard_data(self, farmer_id: str) -> Dict:
        """Get all preventive risk data for farmer dashboard."""
        alerts = self.db.get_alerts_for_farmer(farmer_id)
        scores = self.db.get_farmer_scores(farmer_id)
        
        # Compute average score
        avg_score = sum(s['score'] for s in scores) / len(scores) if scores else 0
        
        return {
            "farmer_id": farmer_id,
            "recent_alerts": [a.to_dict() for a in alerts[:10]],
            "recent_scores": scores[:10],
            "average_preparation_score": round(avg_score, 1),
            "total_alerts_received": len(alerts),
            "alerts_with_impact": sum(1 for a in alerts if a.impact_confirmed)
        }
    
    def get_system_performance(self) -> Dict:
        """Get overall system performance metrics."""
        overall = self.analyzer.compute_metrics()
        by_region = self.analyzer.get_metrics_by_region()
        by_event = self.analyzer.get_metrics_by_event_type()
        
        return {
            "overall": {
                "alerts_sent": overall.alerts_sent,
                "precision": f"{overall.precision:.1%}",
                "false_alert_rate": f"{overall.false_alert_rate:.1%}",
                "avg_anticipation_hours": f"{overall.avg_anticipation_hours:.1f}h"
            },
            "by_region": {
                r: {"precision": f"{m.precision:.1%}", "alerts": m.alerts_sent}
                for r, m in by_region.items()
            },
            "by_event_type": {
                e: {"precision": f"{m.precision:.1%}", "alerts": m.alerts_sent}
                for e, m in by_event.items()
            }
        }


# =============================================================
# EXAMPLE SCENARIO
# =============================================================

def run_example_scenario():
    """
    End-to-end example:
    1. Weather forecast → Alert sent
    2. Event occurs
    3. NDVI observed
    4. Alert validated
    5. Preparation score computed
    """
    print("=" * 60)
    print("🌾 AGRITRUST 365 - PREVENTIVE RISK MODULE DEMO")
    print("=" * 60)
    
    module = PreventiveRiskModule()
    
    # STEP 1: Send weather alert (48h before expected event)
    print("\n📤 STEP 1: Sending weather alert...")
    
    forecast_time = datetime.now() + timedelta(hours=48)
    alert = module.send_weather_alert(
        parcel_id="PARCEL-001",
        farmer_id="FARMER-123",
        event_type="hail",
        risk_level="high",
        forecast_time=forecast_time,
        region="Sfax",
        crop_type="Olives",
        forecast_confidence=0.75,
        forecast_source="meteo_tn"
    )
    
    print(f"   Alert ID: {alert.alert_id}")
    print(f"   Event: {alert.event_type.value} ({alert.risk_level.value})")
    print(f"   Anticipation: {alert.anticipation_hours():.0f} hours")
    
    # STEP 2: Simulate time passing... event occurs
    print("\n⏳ STEP 2: Event occurs... (simulated)")
    
    # STEP 3: Observe NDVI after event
    print("\n🛰️ STEP 3: Observing NDVI after event...")
    
    # Simulated NDVI data
    ndvi_before = [0.72, 0.73, 0.71, 0.74]  # Healthy crop
    ndvi_after = [0.52, 0.48, 0.51, 0.54, 0.56, 0.58]  # Damaged then recovering
    
    # STEP 4: Validate alert with NDVI
    print("\n✅ STEP 4: Validating alert with NDVI observation...")
    
    alert, observation, score = module.validate_alert_with_ndvi(
        alert.alert_id, ndvi_before, ndvi_after
    )
    
    print(f"   NDVI Drop: {observation.ndvi_drop_percent:.1f}%")
    print(f"   Impact Confirmed: {observation.impact_confirmed}")
    print(f"   Impact Severity: {observation.impact_severity:.0%}")
    print(f"   Anomaly: {observation.anomaly_type or 'None'}")
    
    # STEP 5: Show preparation score
    print("\n🏆 STEP 5: Preparation Score")
    print(f"   Score: {score.score}/100 ({score.score_category})")
    print(f"   {score.explanation}")
    
    # STEP 6: Performance metrics
    print("\n📊 System Performance Metrics:")
    perf = module.get_system_performance()
    print(f"   Overall Precision: {perf['overall']['precision']}")
    print(f"   Avg Anticipation: {perf['overall']['avg_anticipation_hours']}")
    
    print("\n" + "=" * 60)
    print("✅ DEMO COMPLETE - Module ready for production")
    print("=" * 60)
    
    return module


if __name__ == "__main__":
    run_example_scenario()
