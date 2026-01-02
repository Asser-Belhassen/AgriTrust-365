# AgriTrust 365 - Phases 4, 5 & 6 Implementation Documentation

## 📋 Overview

This document covers the implementation of three major phases that transform AgriTrust from a static engine into an adaptive, user-friendly, and professional-grade insurance platform.

---

## 🎯 PHASE 4: Learning System

### Objective
Transform the static rule-based system into a **learning system** that improves using real-world feedback and time-series data.

### Components Implemented

#### 1️⃣ Expert Feedback Learning (`core/feedback_learning.py`)

**Purpose**: Store expert validation decisions and use them to improve risk scoring.

**Data Schema - Expert Feedback**:
```python
{
    "claim_id": "FARM_123456",
    "timestamp": "2025-01-01T15:30:00",
    "ai_suspected_fraud": 1,  # 0 or 1
    "ai_risk_score": 0.75,
    "ai_recommended_action": 3,  # 0-3
    "expert_verdict": "fraud",  # 'fraud' or 'no_fraud'
    "expert_confidence": 0.9,
    "region": "Sfax",
    "crop_type": "Olives",
    "ndvi_pattern": {...},  # JSON
    "weather_context": {...},  # JSON
    "claim_amount": 5000.0,
    "satellite_score": 0.65,
    "reward": 1.0,  # Computed
    "reward_type": "true_positive"
}
```

**Reward Signal Logic**:
```
True Positive (AI suspected, expert confirms fraud)  → +1.0
True Negative (AI cleared, expert confirms clean)    → +0.2
False Positive (AI suspected, expert says no fraud) → -0.5
False Negative (AI missed, expert finds fraud)      → -1.0
```

**Contextual Bandit Learner**:
- Groups feedback by (region, crop_type) context
- Learns risk adjustment weights from accumulated rewards
- Persists weights to `data/risk_weights.json`
- All updates are logged for audit

**Integration**:
```python
from core.feedback_learning import store_expert_decision, run_batch_learning

# Store expert decision after field inspection
store_expert_decision(
    claim_id="FARM_123",
    ai_suspected_fraud=True,
    ai_risk_score=0.75,
    ai_action=3,
    expert_verdict="fraud",
    claim_context={
        "region": "Sfax",
        "crop_type": "Olives",
        "satellite_score": 0.65
    }
)

# Run batch learning (e.g., daily cron)
result = run_batch_learning()
```

---

#### 2️⃣ NDVI Time-Series Analysis (`core/ndvi_timeseries.py`)

**Purpose**: Analyze 3-month NDVI evolution to detect fraud patterns.

**Data Schema - NDVI Time Series**:
```python
{
    "parcel_id": "FARM_123",
    "timestamps": ["2024-10-01", "2024-10-06", ...],  # Every 5 days
    "ndvi_values": [0.65, 0.62, 0.45, 0.48, ...],
    "source": "sentinel-2",
    "resolution_days": 5
}
```

**Extracted Temporal Features**:
```python
{
    "mean_ndvi": 0.52,
    "std_ndvi": 0.08,
    "growth_slope": -0.003,  # Linear trend
    "slope_significance": "decreasing",
    
    "sudden_drop_detected": True,
    "sudden_drop_magnitude": -0.20,
    "sudden_drop_date": "2024-10-15",
    
    "recovery_speed": 0.15,  # Per week
    "recovery_assessment": "abnormally_fast",  # ⚠️ Suspicious
    
    "flat_curve_detected": False,
    "flat_duration_days": 0,
    
    "temporal_risk_score": 0.72,
    "anomaly_flags": ["FAST_RECOVERY"],
    "explanation": "Récupération anormalement rapide du NDVI..."
}
```

**Anomaly Detection Rules**:
| Pattern | Detection | Implication |
|---------|-----------|-------------|
| Fast Recovery | NDVI recovers >0.1/week after drop | Possibly fake damage claim |
| Flat Curve | Variance < 0.005 for >15 days | Data manipulation |
| No Drop | Min NDVI > 0.4 despite claim | No actual damage |
| Continuing Decline | Post-drop trend negative | Likely genuine damage |

---

#### 3️⃣ Weather Validation (`core/weather_validation.py`)

**Purpose**: Cross-check claimed incidents with actual weather data.

**Supported Incident Types**:
- `hail` / `grêle`
- `drought` / `sécheresse`
- `flood` / `inondation`
- `frost` / `gel`
- `storm` / `tempête`
- `heat` / `canicule`

**Weather Conditions Schema**:
```python
{
    "date": "2024-10-15",
    "rainfall_mm": 55.0,
    "hail_probability": 0.65,
    "hail_detected": True,
    "temp_min_c": -2.5,
    "temp_max_c": 12.0,
    "frost_detected": True,
    "wind_gust_kmh": 75.0,
    "storm_conditions": True,
    "drought_index": 0.3,
    "days_without_rain": 5
}
```

**Validation Thresholds**:
| Claim Type | Condition Required |
|------------|-------------------|
| Hail | Hail probability > 30% OR hail detected |
| Flood | Rainfall > 50mm |
| Drought | Drought index > 0.6 OR >21 days no rain |
| Frost | Min temp < 0°C |
| Storm | Wind gusts > 60 km/h |

**Output**:
```python
{
    "is_consistent": False,
    "consistency_score": 0.35,
    "inconsistency_flags": ["NO_HAIL_CONDITIONS"],
    "explanation": "Aucune condition de grêle détectée (probabilité: 5%)",
    "recommendation": "⚠️ Incohérence météo - investigation requise"
}
```

---

### Architecture Diagram - Phase 4

```
┌─────────────────────────────────────────────────────────────────┐
│                     AgriTrust 365 - Learning System              │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐       │
│  │  Claim       │───▶│  NDVI Time   │───▶│  Weather     │       │
│  │  Submission  │    │  Series      │    │  Validation  │       │
│  └──────────────┘    │  Analyzer    │    └──────────────┘       │
│                      └──────────────┘           │               │
│                            │                    │               │
│                            ▼                    ▼               │
│                  ┌─────────────────────────────────┐            │
│                  │      Risk Scoring Engine        │            │
│                  │  (Base RL + Learned Adjustments)│            │
│                  └─────────────────────────────────┘            │
│                            │                                    │
│                            ▼                                    │
│                  ┌─────────────────────────────────┐            │
│                  │       Expert Decision           │            │
│                  │    (Human-in-the-Loop)          │            │
│                  └─────────────────────────────────┘            │
│                            │                                    │
│                            ▼                                    │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              Feedback Learning System                     │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐      │   │
│  │  │ Store       │  │ Compute     │  │ Update      │      │   │
│  │  │ Feedback    │─▶│ Rewards     │─▶│ Policy      │      │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘      │   │
│  │                                          │               │   │
│  │                                          ▼               │   │
│  │                              ┌─────────────────┐         │   │
│  │                              │ Risk Weights    │◀────────┘   │
│  │                              │ (JSON)          │             │
│  └──────────────────────────────┴─────────────────┴─────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🎯 PHASE 5: UX Improvements

### Components Implemented

#### 1️⃣ Geographic Visualization (`templates/claims_map.html`)

**Features**:
- Interactive Leaflet.js map centered on Tunisia
- Color-coded markers by claim status:
  - 🟠 Pending (En attente)
  - 🔵 Verified (Vérifié)
  - 🔴 Suspicious (High risk)
  - 🟢 Approved (Traité)
- Marker clustering for high-density areas
- Filters: Region, Crop, Status, Risk Level
- Click-to-details popup
- Real-time statistics sidebar

**Route**: `/map` (insurance_employee only)

---

#### 2️⃣ PWA Offline Mode

**Files Created**:
- `static/manifest.json` - PWA manifest
- `static/sw.js` - Service Worker
- `templates/offline.html` - Offline fallback page

**Capabilities**:
| Feature | Status |
|---------|--------|
| Install as App | ✅ |
| Offline Dashboard Access | ✅ |
| Offline Claim Drafts | ✅ |
| Photo Capture Offline | ✅ |
| Background Sync | ✅ |
| Push Notifications | ✅ |

**Service Worker Strategy**:
- Network-first for HTML pages
- Cache-first for static assets
- POST requests queued when offline
- Automatic sync on reconnection

---

#### 3️⃣ Real SMS Notifications (`utils/notifications.py`)

**Providers**:
- **Primary**: Twilio (if configured)
- **Fallback**: Mock logging (development)

**Configuration**:
```env
TWILIO_ACCOUNT_SID=your_account_sid
TWILIO_AUTH_TOKEN=your_auth_token
TWILIO_PHONE_NUMBER=+15555555555
```

**Notification Templates** (FR/AR):
| Type | French Template |
|------|-----------------|
| claim_submitted | Votre sinistre {claim_id} a été enregistré |
| claim_approved | Bonne nouvelle! Votre sinistre a été approuvé |
| expert_visit | Un expert visitera votre exploitation le {date} |
| payment_sent | Votre indemnisation de {amount} TND a été envoyée |

**Usage**:
```python
from utils.notifications import notify_claim_approved, notify_payment_sent

# Send approval notification
notify_claim_approved("+21612345678", "FARM_123")

# Send payment notification
notify_payment_sent("+21612345678", "FARM_123", 5000.00)
```

---

### Frontend Architecture - Phase 5

```
┌─────────────────────────────────────────────────────────────────┐
│                    AgriTrust 365 - Frontend                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                   Progressive Web App                     │   │
│  │  ┌───────────────┐  ┌───────────────┐  ┌──────────────┐ │   │
│  │  │ Service Worker│  │ IndexedDB     │  │ Cache API    │ │   │
│  │  │ (sw.js)       │  │ (Drafts)      │  │ (Assets)     │ │   │
│  │  └───────────────┘  └───────────────┘  └──────────────┘ │   │
│  └──────────────────────────────────────────────────────────┘   │
│                            │                                     │
│                            ▼                                     │
│  ┌───────────┐  ┌───────────┐  ┌───────────┐  ┌───────────┐    │
│  │ Dashboard │  │ Claims    │  │ Map View  │  │ Chat      │    │
│  │ (index)   │  │ (forms)   │  │ (Leaflet) │  │ (AI)      │    │
│  └───────────┘  └───────────┘  └───────────┘  └───────────┘    │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                  Notification Layer                       │   │
│  │  ┌─────────────────┐        ┌─────────────────┐          │   │
│  │  │ Push Notifications│      │ SMS (Twilio)    │          │   │
│  │  │ (Browser)        │      │ (Backend)       │          │   │
│  │  └─────────────────┘        └─────────────────┘          │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🎯 PHASE 6: Contract Agent Upgrade

### Components Implemented

#### 1️⃣ Source-Cited Answers (`ai/agents/contract_agent.py`)

**Problem Solved**: Answers without source citations are not acceptable for legal/insurance use.

**Solution**: Every answer MUST cite:
- Document name
- Page number
- Article number (if detected)

**Enhanced Metadata Schema**:
```python
{
    "document_name": "CONTRAT TEST",
    "document_version": "2024",
    "page_number": 15,
    "article_number": "Article 7.2",
    "section_title": "FRANCHISE ET EXCLUSIONS",
    "chunk_index": 45,
    "total_chunks": 120
}
```

**Example Cited Answer**:
```
Question: "Quelle est la franchise pour les dégâts de grêle?"

Réponse:
D'après l'Article 7.2 (page 15) du contrat, la franchise applicable aux 
dégâts de grêle est fixée à 10% du montant des dommages, avec un minimum 
de 500 TND.

L'Article 7.3 (page 16) précise que cette franchise peut être réduite à 5% 
si l'assuré a souscrit l'option "Protection Grêle Renforcée".

**Sources consultées:**
- Article 7.2, Page 15 (Franchise grêle standard)
- Article 7.3, Page 16 (Options de franchise)
```

---

#### 2️⃣ Contract Version Comparison

**Purpose**: Compare two contract versions to identify changes.

**Workflow**:
1. Upload Version A (old contract)
2. Upload Version B (new contract)
3. Ask comparison questions

**Comparison Output Format**:
```
Topic: "Exclusions de garantie"
Version ancienne: 2024
Version nouvelle: 2025

**CLAUSES AJOUTÉES (2025):**
- Article 12.4 (page 23): Nouvelle exclusion pour "dommages liés 
  aux ravageurs invasifs"

**CLAUSES SUPPRIMÉES:**
- Article 11.2 (page 20, 2024): L'exclusion pour "négligence mineure" 
  a été retirée

**CLAUSES MODIFIÉES:**
- Article 12.1 (page 22):
  • 2024: Délai de déclaration de 48h
  • 2025: Délai de déclaration étendu à 72h
```

---

### Hallucination Prevention

**SafeContractAgent** implements multiple safeguards:

1. **Source Validation**: Check for citation patterns in response
2. **Uncertainty Detection**: Flag phrases like "il semble", "probablement"
3. **Explicit Not-Found**: If no source, explicitly state it
4. **Confidence Score**: 0-1 score based on citation quality

**Validation Rules**:
```python
# High confidence (0.9): Has citations, no uncertainty
# Medium confidence (0.6): Has citations but some uncertainty
# Low confidence (0.3): No citations found
# Very low (0.1): Explicitly not found
```

---

### RAG Pipeline - Phase 6

```
┌─────────────────────────────────────────────────────────────────┐
│                Contract Agent - Enhanced RAG                     │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                 Document Ingestion                        │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐      │   │
│  │  │ PDF Loader  │─▶│ Metadata    │─▶│ Chunked     │      │   │
│  │  │ (PyPDF)     │  │ Extraction  │  │ Documents   │      │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘      │   │
│  │                         │                                │   │
│  │                         ▼                                │   │
│  │                  ┌─────────────────┐                     │   │
│  │                  │ Enhanced Chunks │                     │   │
│  │                  │ + page_number   │                     │   │
│  │                  │ + article_number│                     │   │
│  │                  │ + section_title │                     │   │
│  │                  │ + version       │                     │   │
│  │                  └─────────────────┘                     │   │
│  └──────────────────────────────────────────────────────────┘   │
│                            │                                     │
│                            ▼                                     │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │           Multi-Version Vector Store (FAISS)              │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐      │   │
│  │  │ Version 2024│  │ Version 2025│  │   ...       │      │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘      │   │
│  └──────────────────────────────────────────────────────────┘   │
│                            │                                     │
│                            ▼                                     │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                  Safe Contract Agent                      │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐      │   │
│  │  │ Retrieve +  │─▶│ Generate    │─▶│ Validate    │      │   │
│  │  │ Citations   │  │ Answer      │  │ Citations   │      │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘      │   │
│  │                                          │               │   │
│  │                                          ▼               │   │
│  │                              ┌─────────────────┐         │   │
│  │                              │ Cited Answer    │         │   │
│  │                              │ + sources[]     │         │   │
│  │                              │ + confidence    │         │   │
│  │                              └─────────────────┘         │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🔒 Safety & Governance Summary

| Rule | Implementation |
|------|----------------|
| Human experts have final authority | Decisions are recommendations only |
| No automatic rejection | All AI scores feed human decision |
| Explainable scores | Every score has reasoning attached |
| Auditable learning | All policy updates logged with timestamps |
| No legal advice | Contract agent only explains what's written |
| Mandatory citations | Answers without sources are flagged |

---

## 📁 Files Created/Modified

### Phase 4 (Learning System)
- `core/feedback_learning.py` - **NEW** - Expert feedback storage & learning
- `core/ndvi_timeseries.py` - **NEW** - NDVI time-series analysis
- `core/weather_validation.py` - **NEW** - Weather-claim validation

### Phase 5 (UX Improvements)
- `templates/claims_map.html` - **NEW** - Leaflet map visualization
- `templates/offline.html` - **NEW** - PWA offline fallback
- `static/manifest.json` - **NEW** - PWA manifest
- `static/sw.js` - **NEW** - Service Worker
- `templates/base.html` - **MODIFIED** - PWA integration
- `routes/claims.py` - **MODIFIED** - Add map route
- `utils/notifications.py` - **MODIFIED** - Real Twilio SMS

### Phase 6 (Contract Agent)
- `ai/agents/contract_agent.py` - **MODIFIED** - Source citations
- `ai/rag/vectorstore.py` - **MODIFIED** - Multi-version support

---

## 🚀 How Learning Improves Trust Over Time

1. **Initial State**: Static risk thresholds based on domain knowledge
2. **Feedback Collection**: Every expert decision is stored with context
3. **Pattern Recognition**: System learns region/crop-specific adjustments
4. **Continuous Improvement**: Weekly batch updates refine weights
5. **Convergence**: Risk scores align with expert judgments over time

**Example Evolution**:
```
Week 1: Olives in Sfax → base_risk = 0.5
Week 8: 15 cases reviewed, 80% confirmed fraud
         → learned_adjustment = +0.12
Week 16: 30 cases, pattern confirmed
         → Olives+Sfax now flagged at 0.62 base risk
```

This creates a **virtuous cycle** where:
- Better predictions → fewer false positives
- Less expert time wasted → more capacity
- More feedback → even better predictions

---

*Document generated for AgriTrust 365 Phase 4-5-6 Implementation*
*Version 1.0 - January 2026*
