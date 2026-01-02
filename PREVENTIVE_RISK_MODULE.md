# Advanced Preventive Risk Module - Documentation

## 📋 Overview

The **Preventive Risk Module** is a closed-loop prevention system that:

1. **Alerts BEFORE** weather risks occur
2. **Observes** crop impact AFTER events (via NDVI)
3. **Evaluates** alert accuracy over time
4. **Computes** a non-punitive "preparation score" for farmers

**⚠️ SAFETY**: This module is **INFORMATIONAL ONLY**. It **NEVER** rejects claims or makes decisions.

---

## 📐 Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                     PREVENTIVE RISK MODULE                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    1️⃣ PRE-EVENT PHASE                        │  │
│  │                                                               │  │
│  │   Weather Forecast ───► Risk Assessment ───► Alert Sent      │  │
│  │        (API)              (thresholds)        (SMS/Push)     │  │
│  │                                                               │  │
│  │   Data Stored:                                                │  │
│  │   • alert_id, parcel_id, farmer_id                           │  │
│  │   • event_type, risk_level                                   │  │
│  │   • forecast_time, sent_time                                 │  │
│  │   • anticipation_hours                                       │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                              │                                      │
│                              ▼ (Time passes, event occurs)          │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    2️⃣ POST-EVENT PHASE                        │  │
│  │                                                               │  │
│  │   NDVI Before ─────►  NDVI Anomaly  ─────► Impact Assessment │  │
│  │   (2 weeks pre)       Scorer             (confirmed/severity)│  │
│  │                           │                                   │  │
│  │   NDVI After  ─────►      │                                   │  │
│  │   (2-4 weeks post)        ▼                                   │  │
│  │                    Anomaly Detection:                         │  │
│  │                    • sudden_drop                              │  │
│  │                    • delayed_recovery                         │  │
│  │                    • abnormal_stability                       │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                              │                                      │
│                              ▼                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    3️⃣ LINKING PHASE                           │  │
│  │                                                               │  │
│  │   Alert ────────────► Alert-NDVI ──────────► Validated Alert │  │
│  │   (pre-event)          Linker               (post-event)     │  │
│  │                           │                                   │  │
│  │                           ▼                                   │  │
│  │                    Update alert with:                         │  │
│  │                    • impact_confirmed (bool)                  │  │
│  │                    • impact_severity (0-1)                    │  │
│  │                    • ndvi_observation_id                      │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                              │                                      │
│              ┌───────────────┴───────────────┐                     │
│              ▼                               ▼                     │
│  ┌─────────────────────────┐   ┌─────────────────────────────────┐ │
│  │ 4️⃣ PREPARATION SCORE    │   │ 5️⃣ PERFORMANCE ANALYTICS        │ │
│  │                         │   │                                  │ │
│  │ Inputs:                 │   │ Metrics:                         │ │
│  │ • alert_received        │   │ • alerts_sent                    │ │
│  │ • anticipation_hours    │   │ • precision (true positives)     │ │
│  │ • impact_severity       │   │ • false_alert_rate               │ │
│  │                         │   │ • missed_event_rate              │ │
│  │ Output:                 │   │ • avg_anticipation_hours         │ │
│  │ • score (0-100)         │   │                                  │ │
│  │ • category              │   │ Group by:                        │ │
│  │ • explanation           │   │ • region                         │ │
│  │                         │   │ • crop_type                      │ │
│  │ ⚠️ INFORMATIONAL ONLY   │   │ • event_type                     │ │
│  └─────────────────────────┘   └─────────────────────────────────┘ │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🗄️ Data Schemas

### 1. WeatherAlert

```python
@dataclass
class WeatherAlert:
    alert_id: str              # "ALT-A1B2C3D4"
    parcel_id: str             # "PARCEL-001"
    farmer_id: str             # "FARMER-123"
    event_type: EventType      # hail, drought, frost, heat, storm, flood
    risk_level: RiskLevel      # low, moderate, high, critical
    forecast_time: datetime    # When event is expected
    sent_time: datetime        # When alert was sent
    channel: AlertChannel      # sms, dashboard, email, push
    
    # Context
    region: str                # "Sfax"
    crop_type: str             # "Olives"
    forecast_confidence: float # 0.75
    forecast_source: str       # "meteo_tn"
    
    # Post-validation (filled later)
    validated: bool            # False → True
    impact_confirmed: bool     # Was there real damage?
    impact_severity: float     # 0-1 scale
    ndvi_observation_id: str   # Link to observation
```

### 2. NDVIObservation

```python
@dataclass
class NDVIObservation:
    observation_id: str        # "OBS-12345678"
    alert_id: str              # Links to alert
    parcel_id: str
    
    # Timing
    event_date: datetime
    observation_date: datetime
    
    # Measurements
    ndvi_pre_event: float      # 0.72 (healthy)
    ndvi_post_event: float     # 0.52 (damaged)
    ndvi_drop: float           # 0.20
    ndvi_drop_percent: float   # 27.8%
    
    # Anomaly detection
    anomaly_detected: bool
    anomaly_type: str          # "sudden_drop", "abnormally_fast_recovery"
    recovery_rate: float       # NDVI units per week
    
    # Assessment
    impact_confirmed: bool
    impact_severity: float     # 0-1
    explanation: str           # Human-readable
```

### 3. PreparationScore

```python
@dataclass
class PreparationScore:
    farmer_id: str
    parcel_id: str
    event_type: str
    event_date: datetime
    
    # Inputs
    alert_received: bool
    anticipation_hours: float
    impact_severity: float
    
    # Output
    score: float               # 0-100
    score_category: str        # excellent, good, moderate, needs_improvement
    explanation: str           # With disclaimer!
```

### 4. AlertPerformanceMetrics

```python
@dataclass
class AlertPerformanceMetrics:
    # Grouping
    region: str
    crop_type: str
    event_type: str
    period_start: datetime
    period_end: datetime
    
    # Counts
    alerts_sent: int
    alerts_with_real_impact: int
    alerts_false_positive: int
    events_missed: int
    
    # Rates
    precision: float           # alerts_with_impact / alerts_sent
    false_alert_rate: float
    missed_event_rate: float
    
    # Timing
    avg_anticipation_hours: float
```

---

## 🧮 Preparation Score Formula

```
PREPARATION SCORE (0-100)

┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│  Base Score = 50 points                                         │
│                                                                 │
│  + Alert Received Bonus:                                        │
│    • Alert received before event: +20 points                    │
│    • No alert: +0 points                                        │
│                                                                 │
│  + Anticipation Bonus (if alert received):                      │
│    • ≥48h before event: +20 points                              │
│    • ≥24h before event: +15 points                              │
│    • ≥12h before event: +10 points                              │
│    • ≥6h before event: +5 points                                │
│    • <6h before event: +2 points                                │
│                                                                 │
│  + Impact Mitigation Bonus (if alert received & low severity):  │
│    • Severity < 50%: +(0.5 - severity) × 20 points              │
│    • Example: 30% severity → +4 points                          │
│                                                                 │
│  FINAL SCORE = min(100, max(0, sum of above))                   │
│                                                                 │
│  Categories:                                                    │
│    • 85-100: excellent                                          │
│    • 70-84: good                                                │
│    • 50-69: moderate                                            │
│    • 0-49: needs_improvement                                    │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

⚠️ DISCLAIMER ALWAYS INCLUDED:
"Ce score est informatif et n'affecte pas vos droits d'indemnisation."
```

---

## 📊 NDVI Anomaly Detection Thresholds

| Anomaly Type | Detection Rule | Implication |
|--------------|----------------|-------------|
| `sudden_drop` | NDVI drop ≥ 15% | Consistent with claimed damage |
| `abnormally_fast_recovery` | Recovery > 0.08 NDVI/week | Suspicious - possible false claim |
| `abnormal_stability` | Post-event std < 0.02 + drop > 10% | Suspicious - data may be manipulated |
| (Normal damage) | Slow recovery < 0.02 NDVI/week | Severe genuine damage |

---

## 🚀 Usage Examples

### Send a Weather Alert

```python
from core.preventive_risk import PreventiveRiskModule, datetime, timedelta

module = PreventiveRiskModule()

# Alert farmer about incoming hail
alert = module.send_weather_alert(
    parcel_id="PARCEL-001",
    farmer_id="FARMER-123",
    event_type="hail",
    risk_level="high",
    forecast_time=datetime.now() + timedelta(hours=36),
    region="Sfax",
    crop_type="Olives",
    forecast_confidence=0.80,
    forecast_source="meteo_tn"
)

print(f"Alert sent: {alert.alert_id}")
# Output: Alert sent: ALT-A1B2C3D4
```

### Validate Alert with NDVI

```python
# After the event, validate with NDVI observations
ndvi_before = [0.72, 0.73, 0.71, 0.74]  # Healthy
ndvi_after = [0.52, 0.48, 0.51, 0.54, 0.56, 0.58]  # Damaged

alert, observation, score = module.validate_alert_with_ndvi(
    alert_id="ALT-A1B2C3D4",
    ndvi_before=ndvi_before,
    ndvi_after=ndvi_after
)

print(f"Impact confirmed: {observation.impact_confirmed}")
print(f"Severity: {observation.impact_severity:.0%}")
print(f"Preparation score: {score.score}/100 ({score.score_category})")

# Output:
# Impact confirmed: True
# Severity: 77%
# Preparation score: 85.0/100 (excellent)
```

### Get Performance Metrics

```python
# Get overall metrics
perf = module.get_system_performance()

print(f"Precision: {perf['overall']['precision']}")
print(f"Avg anticipation: {perf['overall']['avg_anticipation_hours']}")

# Get metrics by region
by_region = perf['by_region']
for region, metrics in by_region.items():
    print(f"{region}: {metrics['precision']} precision, {metrics['alerts']} alerts")
```

### Get Farmer Dashboard Data

```python
# Get all preventive risk data for a farmer
data = module.get_farmer_dashboard_data("FARMER-123")

print(f"Average preparation score: {data['average_preparation_score']}")
print(f"Total alerts received: {data['total_alerts_received']}")
print(f"Alerts with real impact: {data['alerts_with_impact']}")
```

---

## 🔧 End-to-End Scenario

```
Timeline:
─────────────────────────────────────────────────────────────────────

Day 0 (Morning)
│
├── 🛰️ Weather forecast: Hail risk in Sfax region (75% confidence)
│   └── 📤 Alert sent to FARMER-123 via SMS
│       "AgriTrust 365 🔴 ALERTE HIGH: Risque de grêle prévu 
│        dans ~48h sur votre parcelle..."
│
├── Stored: alert_id=ALT-A1B2C3D4
│           anticipation_hours=48
│
Day 2 (Afternoon)
│
├── 🌧️ Hail event occurs
│
Day 21 (3 weeks later)
│
├── 🛰️ NDVI observation triggered
│   ├── NDVI before event: [0.72, 0.73, 0.71, 0.74] → avg 0.725
│   ├── NDVI after event: [0.52, 0.48, 0.51, 0.54, 0.56, 0.58] → avg 0.531
│   └── Drop: 26.7%
│
├── 📊 Anomaly analysis:
│   ├── anomaly_type: "sudden_drop" (consistent with hail)
│   ├── impact_confirmed: True
│   └── impact_severity: 77%
│
├── ✅ Alert validated:
│   ├── impact_confirmed: True
│   └── ndvi_observation_id: OBS-12345678
│
└── 🏆 Preparation score computed:
    ├── Base: 50 points
    ├── Alert received: +20 points
    ├── Anticipation (48h): +15 points
    ├── Total: 85/100 (excellent)
    └── ⚠️ "Ce score est informatif et n'affecte pas vos droits d'indemnisation."
```

---

## 🔒 Safety & Governance

| Rule | Implementation |
|------|----------------|
| Alerts are warnings, not decisions | SMS text clearly says "Prenez les mesures..." |
| No automatic claim rejection | Module has NO access to claim status |
| Preparation score is non-punitive | Disclaimer embedded in every explanation |
| All outputs are explainable | Every score/observation has human-readable explanation |
| Full audit trail | All alerts, observations, scores stored in SQLite |
| Farmers understand the score | Category names + explanations in French |

---

## 📁 Files

| File | Description |
|------|-------------|
| `core/preventive_risk.py` | Main module with all classes |
| `web/data/preventive_risk.db` | SQLite database (auto-created) |

---

## 🧪 Testing

```bash
# Run example scenario
python core/preventive_risk.py
```

Expected output:
```
============================================================
🌾 AGRITRUST 365 - PREVENTIVE RISK MODULE DEMO
============================================================

📤 STEP 1: Sending weather alert...
📱 [ALERT SMS] → FARMER-123: AgriTrust 365 🔴 ALERTE HIGH...
   Alert ID: ALT-AA401436
   Event: hail (high)
   Anticipation: 48 hours

⏳ STEP 2: Event occurs... (simulated)

🛰️ STEP 3: Observing NDVI after event...

✅ STEP 4: Validating alert with NDVI observation...
   NDVI Drop: 26.7%
   Impact Confirmed: True
   Impact Severity: 77%
   Anomaly: sudden_drop

🏆 STEP 5: Preparation Score
   Score: 85.0/100 (excellent)
   Score de base: 50 points | Alerte reçue: +20 points | ...

📊 System Performance Metrics:
   Overall Precision: 50.0%
   Avg Anticipation: 48.0h

============================================================
✅ DEMO COMPLETE - Module ready for production
============================================================
```

---

*Document generated for AgriTrust 365 Preventive Risk Module*
*Version 1.0 - January 2026*
