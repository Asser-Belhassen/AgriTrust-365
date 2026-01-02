# PHASE 7: Proactive Risk Management & Trust Platform Architecture

## 1. Revised Architecture Diagram

```mermaid
graph TD
    %% Input Sources
    GPS[Parcel GPS & Micro-climate] --> ContextEngine
    Crop[Crop & Phenological Stage] --> ContextEngine
    Weather[Real Weather Forecast 72h] --> ContextEngine
    Histo[Local Historical Data] --> ContextEngine

    %% Module 1: Context-Aware Proactive Alert System
    subgraph "Context-Aware Alert Engine"
        ContextEngine[Phenology-Logic Engine]
        ContextEngine -->|T-3 Days| WarningAlert[Warning: Prep Advised]
        ContextEngine -->|T-24 Hours| UrgentAlert[Urgent: Action Req]
    end

    %% Module 2: Global Confidence Score
    subgraph "Trust Engine & Reality Loop"
        Claim[Claim Declaration] --> TrustCalc
        WeatherReal[Weather Station Data] --> TrustCalc
        NDVI[NDVI Anomaly Analysis] --> TrustCalc
        ControlZone[Control Zone Comparison] --> NDVI
        
        TrustCalc[Trust Score Algorithm]
        TrustCalc -->|Weighted Avg| ConfidenceScore[Global Confidence Score 0-100%]
        
        TrustCalc --> Gauge[Visual Gauge Low/Med/High]
        TrustCalc --> TextExpl[Natural Language Explanation]
    end

    %% Module 3: AI Governance
    subgraph "Governance & Audit"
        ConfidenceScore --> HumanLoop[Human Decision Support]
        HumanLoop --> Audit[AI Audit Journal]
        Alerts --> Audit
        
        Audit -->|Export| RegReport[Regulatory Report PDF/CSV]
        
        Collusion[Soft Collusion Detector]
        ClaimsData --> Collusion
        Collusion -->|Spatial/Temporal Anomaly| FlagInvestigation[Flag for Investigation]
    end

    %% Module 5: Multilingual UX
    subgraph "Inclusive UX"
        Notify[Notification System]
        Notify -->|Formal| Arabic[Standard Arabic]
        Notify -->|Local| Derja[Tunisian Derja]
        Notify -->|Admin| French[French]
    end

    WarningAlert --> Notify
    UrgentAlert --> Notify
```

## 2. Data Schema

### ConfidenceScore
Stores the synthesized truth score for a specific claim.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Unique identifier |
| `claim_id` | UUID | Link to the specific claim |
| `total_score` | Float (0.0-1.0) | The final synthesized trust score |
| `weather_score` | Float (0.0-1.0) | Sub-score: Consistency with weather data |
| `ndvi_score` | Float (0.0-1.0) | Sub-score: Consistency with satellite vegetation drop |
| `historical_score` | Float (0.0-1.0) | Sub-score: Consistency with regional history |
| `control_zone_diff` | Float | Difference vs neighbor parcels (Control Zone) |
| `confidence_level` | String | "LOW", "MEDIUM", "HIGH" |
| `explanation` | Text | Generated explanation text (e.g., "Score High because...") |
| `calculation_version` | String | Version of the algo used (for audit) |

### AuditLog
Immutable record of all AI triggers and human decisions.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Unique identifier |
| `timestamp` | DateTime | Exact time of the event |
| `trigger_type` | String | "ALERT_GENERATION", "TRUST_CALCULATION", "HUMAN_DECISION" |
| `entity_id` | String | ID of Claim, Alert, or User involved |
| `inputs_hash` | String (SHA256) | Hash of input data to verify integrity later |
| `model_version` | String | Version of the model/rules active at that time |
| `decision_metadata` | JSON | Full context (scores, thresholds used, user ID) |

## 3. Multilingual Strategy (Derja & Formal)

**Strategy:**
We utilize a **Tiered Fallback System** with a strict mapping for the Tunisian Dialect (Derja).

1.  **Key-Value Structure**: All text is abstracted into keys (e.g., `alert.hail.warning`).
2.  **Derja Engine (`tn_derja`)**:
    *   Uses Romanized support (Arabizi) or Arabic Script based on user preference.
    *   Focuses on agricultural terminology (e.g., using "Tobrourri" for hail instead of standard arabic "Barad" if synonymous in region).
3.  **Fallback**: `tn_derja` -> `ar_standard` -> `fr_admin`.

**Technical implementation plan (Core):**
```python
LOCALES = {
    'fr': 'French (Admin/Expert)',
    'ar': 'Modern Standard Arabic (Formal)',
    'tn_derja': 'Tunisian Dialect (Farmer Intimacy)'
}

# Example Dictionary
TRANSLATIONS = {
    'alert_hail_warning': {
        'fr': "Alerte : Risque de grêle dans 24h. Protégez vos cultures.",
        'ar': "تنبيه: خطر تساقط البرد خلال 24 ساعة. قم بحماية محاصيلك.",
        'tn_derja': "Radd balek! Fama tbrouri jey ghodwa. Ghatti el crops mte3ek fissa3."
    }
}
```

## 4. Scenario Walkthrough: The "Hail Event" Cycle

**Day T-3 (Warning):**
1.  **Input**: Weather API predicts 40% chance of hail in Siliana.
2.  **Context Engine**: Checks Siliana crops. Finds "Apple Orchards" in "Flowering Stage" (High Vulnerability).
3.  **Action**: System sends specific warning.
    *   *System*: "Warning: Hail possible. Apples are flowering. Deploy nets if available."
    *   *Farmer (SMS in Derja)*: "Ya Salah, fama risque 9wi mta3 tbrouri nhar la7ad. El toffe7 mta3ek mnawar, 7ott el chbak ken tnajjem."

**Day T+1 (The Event):**
1.  **Event**: Hail storm actually hits.
2.  **Farmer**: Files a claim via App. "Grosse grêle, 50% dégâts".

**Day T+3 (Reality Loop & Scoring):**
1.  **Validation**:
    *   *Weather*: Confirmed hail in Siliana at that hour. (Score: 1.0)
    *   *NDVI*: Satellite shows 35% drop in vegetation index for the parcel. (Score: 0.9)
    *   *Control Zone*: Neighboring apple orchard (non-protected) also shows drop. Neighboring wheat field (harvested) shows no change. (consistency check passed).
2.  **Calculation**: Weighted Average > 90%.
3.  **Output**: **Global Confidence Score: 95% (HIGH)**.
4.  **UI Display**: "Confiance Élevée: Radar confirme la grêle et le satellite montre une chute brutale de végétation."

**Day T+7 (Audit & Close):**
1.  **Human**: Insurer sees Green Gauge. Clicks "Approve Fast-Track".
2.  **Audit**: Logs "Decision: Approved | Score: 0.95 | Model: v2.1".
3.  **Export**: Included in monthly "Regulatory Report - Siliana Region".
