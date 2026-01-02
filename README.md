# AgriTrust 365 🌾🛡️
## Plateforme Intelligente d'Assurance Agricole et Détection de Fraudesk-based web application for intelligent agricultural insurance management with AI-powered risk prediction, fraud detection, and claim processing for Tunisian farmers.

## Features

- **🔮 Predictive Risk Analysis**: Forecast agricultural sinistres before they occur using climate data and satellite imagery
- **🤖 AI Chatbot Assistant**: Conversational interface for insurance queries, risk analysis, and claim guidance
- **📊 Fraud Detection**: Automated fraud scoring based on claim amount and historical patterns
- **🛰️ Satellite Validation**: NDVI-based crop health monitoring and event verification
- **📝 Claim Management**: Complete workflow from declaration to analyst decision
- **💰 Actuarial Pricing**: Risk-based premium calculation with clustering
- **🎯 RL-Based Triage**: Reinforcement learning for optimal claim processing decisions

## Architecture

```
FINALhack1.0/
├── web/                          # Flask web application
│   ├── app.py                    # Main Flask app with routes
│   ├── ai/
│   │   ├── agents/
│   │   │   ├── prediction_agent.py   # Climate-based risk forecasting
│   │   │   ├── fraud_agent.py        # Fraud scoring
│   │   │   ├── claim_agent.py        # Claim validation
│   │   │   └── contract_agent.py     # RAG for contract Q&A
│   │   ├── core/
│   │   │   └── llm.py                # Conversational Mock LLM
│   │   └── rag/
│   │       ├── loader.py             # PDF contract loading
│   │       └── vectorstore.py        # FAISS embeddings
│   ├── templates/                # HTML templates
│   └── static/                   # CSS, JS, images
├── core/                         # Business logic modules
│   ├── satellite.py              # NDVI & climate stress analysis
│   ├── climate_lookup.py         # Historical climate data
│   ├── rl_decision.py            # RL-based claim triage
│   ├── pricing.py                # Premium calculation
│   ├── clustering.py             # Risk segmentation
│   └── fraud_score.py            # Fraud detection
├── data/
│   ├── farmers.csv               # Farmer & claim data
│   └── climate.csv               # Climate indicators
├── models/
│   └── clustering_model.joblib   # Pre-trained risk clustering
└── requirements.txt
```

## Setup

### Prerequisites

- Python 3.10+
- pip

### Installation

1. Clone the repository:
   ```bash
   git clone <repo-url>
   cd FINALhack1.0
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate  # Windows
   # or
   source .venv/bin/activate  # Linux/Mac
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Running the Application

### Start the Web Server

```bash
cd web
python app.py
```

Application: http://127.0.0.1:5000

### Default Users

**Insurance Employee:**
- Username: `admin`
- Password: `admin`

**Farmer:**
- Username: `farmer`
- Password: `farmer`

## Usage

### Web Interface

1. **Login** at http://127.0.0.1:5000/login
2. **Dashboard**: View claims, analytics, and risk segments
3. **AI Chatbot**: Click the chat bubble (💬) in bottom-right corner

### AI Chatbot Capabilities

#### Greetings & Help
```
"Bonjour"
"Que peux-tu faire ?"
```

#### Predictive Risk Analysis
```
"Y a-t-il un risque climatique cette semaine ?"
"Prévision de risque pour Kairouan"
"Quel est le risque de sécheresse ?"
```

#### Fraud Analysis
```
"Analyse le risque pour 15000 TND avec 4 sinistres"
"Score de fraude pour 20000 dinars"
```

#### Insurance Questions
```
"C'est quoi une prime d'assurance ?"
"Quelle est la couverture ?"
"Comment fonctionne l'indemnisation ?"
```

#### Claim Declaration
```
"Je veux déclarer un sinistre"
"Comment déclarer un sinistre ?"
```

### REST API Endpoints

#### Chat with AI Assistant
```bash
curl -X POST http://127.0.0.1:5000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "Y a-t-il un risque climatique ?"}'
```

#### Satellite Validation
```bash
curl -X POST http://127.0.0.1:5000/api/claim/<claim_id>/satellite \
  -H "Content-Type: application/json" \
  -d '{"id_agriculteur":"AGR_001", "ndvi_mean":0.35, ...}'
```

#### RL Decision
```bash
curl -X POST http://127.0.0.1:5000/api/claim/decision \
  -H "Content-Type: application/json" \
  -d '{"probability_sinistre":0.8, "montant_indemnisation_tnd":5000, ...}'
```

## How It Works

### Predictive Risk System

The prediction agent analyzes:
- **🌧️ Precipitation Anomalies**: Detects drought conditions (< -30mm = severe risk)
- **🌡️ Temperature Anomalies**: Identifies heat stress (> 3°C = high risk)
- **🏜️ Drought Risk Index**: Historical drought patterns (> 0.7 = elevated risk)
- **📍 Regional Patterns**: Zone-specific risk profiles (Kairouan, Kasserine = drought-prone)

Returns:
- Risk level (FAIBLE/MODÉRÉ/ÉLEVÉ)
- Specific warnings (⚠️)
- Actionable recommendations (💡)

### Satellite Validation

Uses NDVI (Normalized Difference Vegetation Index) to:
1. Compare current vegetation health vs. historical baseline
2. Calculate NDVI drop ratio (< -25% = event detected)
3. Cross-reference with climate stress indicators
4. Generate satellite confidence score (0-1)

### Fraud Detection

Scores claims based on:
- Claim amount (> 10,000 TND = +0.5 risk)
- Previous claims count (> 3 = +0.5 risk)
- Score ≥ 0.7 = flagged for review

### RL-Based Claim Triage

Recommends optimal action:
- **AUTO_PAY**: High confidence, low cost
- **ASK_DOCS**: Medium confidence, request documentation
- **REMOTE_CHECK**: Lower confidence, remote verification
- **FIELD_EXPERT**: High stakes, on-site inspection

## AI Chatbot Implementation

The chatbot uses a **context-aware Mock LLM** (`web/ai/core/llm.py`) that:
- Detects user intent via regex patterns
- Routes to appropriate agents (prediction, fraud, claim)
- Returns conversational, helpful responses
- No external API calls required

**Intent Detection:**
- Greetings: `bonjour`, `salut`, `hello`
- Prediction: `prévision`, `risque climatique`, `alerte`
- Fraud: `analyse risque` + amounts in TND
- Claims: `sinistre`, `déclaration`
- Insurance: `assurance`, `prime`, `garantie`

## Development

### Project Structure Notes

- **Mock LLM**: Uses regex-based intent detection for deterministic responses
- **Climate Data**: 19 columns including precipitation, temperature, drought indices
- **Satellite Module**: Computes NDVI drops and climate stress scores
- **RL Agent**: Cost-based decision optimization (not ML-trained, rule-based)

### Testing Agents

```bash
# Test prediction agent
python test_agents.py

# Test full environment
python reproduce_full.py
```

## Configuration

Key files:
- `data/farmers.csv`: Farmer profiles and claim history
- `data/climate.csv`: Historical climate indicators by region/season
- `models/clustering_model.joblib`: Pre-trained risk segmentation model

## Future Enhancements

- ✅ **Predictive Risk System** (Implemented)
- ✅ **Conversational AI Chatbot** (Implemented)
- 🔄 Integration with real LLM (Gemini, GPT-4)
- 🔄 Real-time satellite data API
- 🔄 Mobile app for farmers
- 🔄 SMS alerts for risk warnings
- 🔄 Database persistence (currently in-memory)
- 🔄 Multi-language support (Arabic, French, English)

## Tech Stack

- **Backend**: Flask, Pandas, NumPy
- **AI/ML**: LangChain, FAISS, HuggingFace Transformers, Sentence-Transformers
- **Frontend**: HTML, CSS, JavaScript (Vanilla)
- **Data**: CSV-based (farmers, climate)
- **Models**: Scikit-learn (clustering), Custom RL agent

## License

MIT

## Contributing

Contributions welcome! Please submit issues and pull requests.

## Authors

Sonbla AI Team - Agricultural Insurance Innovation Hackathon 2025
