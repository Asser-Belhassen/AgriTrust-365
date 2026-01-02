# Insurance Claim Management Web Application

## Overview

This web application provides a professional workflow for insurance analysts to review agricultural insurance claims. The system guides analysts through evidence collection, risk assessment, and decision-making without directly declaring fraud.

## User Flow

### Step 1: Claim Selection (Entry Point)
- **Route:** `/`
- **Purpose:** Analyst selects a claim from the dashboard
- **What analyst sees:** Claim ID, farmer info, declared event, amount claimed
- **No fraud assessment at this stage**

### Step 2: Satellite Evidence Check
- **Route:** `/claim/<claim_id>/satellite`
- **Purpose:** Verify if the event was physically confirmed
- **What analyst sees:**
  - ✅ Event confirmed by satellite (or ⚠️ not confirmed)
  - Satellite confidence score (0-100%)
  - NDVI drop ratio
  - Climate stress indicators
- **Answers:** "Did the event physically happen?" (NOT "Is the client lying?")

### Step 3: Risk & Pricing Context
- **Route:** `/claim/<claim_id>/risk-pricing`
- **Purpose:** Understand financial exposure and uncertainty
- **What analyst sees:**
  - Probability of loss
  - Expected loss (Pure Premium)
  - Technical Premium (adjusted for uncertainty)
  - Risk factors breakdown
- **Helps understand:** Financial exposure, uncertainty level, automation safety

### Step 4: RL Recommendation
- **Route:** `/claim/<claim_id>/recommendation`
- **Purpose:** Get cost-effective action recommendation
- **What RL receives:**
  - `satellite_score`
  - `probability_sinistre`
  - `montant_indemnisation_tnd`
  - `yield_volatility`
  - `score_confiance_dynamique`
- **What RL returns:**
  - Recommended action (AUTO_PAY, ASK_DOCS, REMOTE_CHECK, FIELD_EXPERT)
  - Cost breakdown for all actions
  - Expected costs comparison
- **Answers:** "What is the most cost-effective and safe action?"

### Step 5: Analyst Decision
- **Route:** `/claim/<claim_id>/decision`
- **Purpose:** Analyst makes final decision
- **What analyst sees:**
  - All evidence summary
  - RL recommendation
  - Cost breakdown
  - Ability to accept or override RL recommendation
  - Justification field (required if overriding)
- **Critical:** RL assists, human decides

## How Fraud is Actually Detected

Fraud is **not** declared by the system. It is confirmed through investigation:

| Situation | Interpretation |
|-----------|---------------|
| Satellite confirms + RL says AUTO_PAY | Very low fraud risk |
| Satellite weak + RL says REMOTE_CHECK | Some suspicion |
| Docs requested + inconsistencies found | Fraud likely |
| Expert visit contradicts declaration | Fraud confirmed |

**Fraud is confirmed only after investigation, not by ML.**

## Running the Application

```bash
cd web
python app.py
```

Then open your browser to: `http://localhost:5000`

## API Endpoints

- `POST /api/claim/<claim_id>/satellite` - Get satellite validation (JSON)
- `POST /api/claim/decision` - Get RL recommendation (JSON)

## Key Features

✅ Professional insurance workflow
✅ No direct fraud accusations
✅ Evidence-based decision making
✅ Cost-effective action recommendations
✅ Human-in-the-loop decision making
✅ Clear visual feedback and explanations

