from flask import Blueprint, request, render_template, redirect, url_for, session, flash, current_app, jsonify
import pandas as pd
import random
from datetime import datetime
from database import get_all_claims, get_farmer_claims, save_claim, update_claim_status
from app_state import satellite, rl, compute_pure_premium, compute_technical_premium
from utils.notifications import send_sms_notification, notify_farmer_claim_update

claims_bp = Blueprint('claims', __name__)

@claims_bp.route("/")
def index():
    if 'user' not in session:
        return redirect(url_for('auth.login'))

    user_role = session.get('role')
    
    if user_role == 'agriculture_client':
        farmer_id = session.get('farmer_id')
        df_user = get_farmer_claims(farmer_id)
        sample_claims = df_user.to_dict('records')
    else:
        df_all = get_all_claims()
        sample_claims = df_all.head(20).to_dict('records')
        
    
    # Dashboard Vital Signs (New)
    stats = {
        'alerts_active': 0,
        'ai_confidence_avg': 0,
        'fraud_blocked': 0
    }
    
    if user_role == 'insurance_employee':
        try:
            # 1. Get Preventive Alerts
            from routes.preventive import get_module as get_prev_module
            prev_mod = get_prev_module()
            stats['alerts_active'] = len(prev_mod.get_recent_alerts(limit=5))
            
            # 2. Get AI Stats from recent claims
            if sample_claims:
                scores = [c.get('score_confiance_dynamique', 0.5) for c in sample_claims]
                stats['ai_confidence_avg'] = int(sum(scores) / len(scores) * 100) if scores else 0
            
            # 3. Get Fraud Stats (mock or real)
            stats['fraud_blocked'] = sum(1 for c in sample_claims if c.get('statut') == 'Rejeté')
            
        except Exception as e:
            print(f"Dashboard Stats Error: {e}")

    return render_template("index.html", 
                         claims=sample_claims, 
                         user_role=user_role, 
                         user_name=session.get('name'),
                         dashboard_stats=stats)

@claims_bp.route("/declare-claim", methods=["GET", "POST"])
def declare_claim():
    if 'user' not in session or session.get('role') != 'agriculture_client':
        return redirect(url_for('auth.login'))
    
    if request.method == "POST":
        culture = request.form.get("culture")
        gouvernorat = request.form.get("gouvernorat")
        surface = float(request.form.get("surface", 0))
        date_sinistre = request.form.get("date_sinistre")
        
        new_id = f"FARM_{random.randint(100000, 999999)}"
        montant = surface * random.randint(500, 1500)
        
        new_claim = {
            "id_agriculteur": new_id,
            "annee": datetime.now().year,
            "saison": "Saison Actuelle",
            "gouvernorat": gouvernorat,
            "delegation": "Délégation Locale",
            "region": gouvernorat,
            "zone_bioclimatique": "Zone A",
            "culture": culture,
            "surface_ha": surface,
            "production_tonnes": surface * 2.5,
            "yield_per_ha": 2.5,
            "montant_indemnisation_tnd": montant,
            "date_sinistre": date_sinistre,
            "statut": "En attente",
            "sinistre_triggered": 1,
            "probability_sinistre": 0.85,
            "ndvi_mean": 0.35,
            "yield_volatility": 0.12,
            "score_confiance_dynamique": 0.65
        }
        
        save_claim(new_claim)
        
        # Notify via Mock SMS
        send_sms_notification("+216-XX-XXX-XXX", f"Sonbla AI: Votre sinistre {new_id} a été déclaré avec succès.")
        
        flash("Votre déclaration a été enregistrée avec succès !", "success")
        return redirect(url_for('claims.index'))
        
    return render_template("declare_claim.html")

@claims_bp.route("/claim/<claim_id>")
def claim_detail(claim_id):
    if 'user' not in session:
        return redirect(url_for('auth.login'))

    if session.get('role') == 'agriculture_client':
        if str(claim_id) != str(session.get('farmer_id')):
             return "Accès non autorisé à ce sinistre.", 403

    conn = get_farmer_claims(claim_id) # Reuse this for single claim fetch
    if len(conn) == 0:
        return "Sinistre introuvable", 404
    
    claim = conn.iloc[0].to_dict()
    return render_template("claim_detail.html", claim=claim)

@claims_bp.route("/claim/<claim_id>/satellite", methods=["GET", "POST"])
def check_satellite(claim_id):
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return redirect(url_for('auth.login'))
        
    df = get_all_claims()
    claim_row = df[df["id_agriculteur"] == claim_id]
    if len(claim_row) == 0: return "Sinistre introuvable", 404
    claim = claim_row.iloc[0].to_dict()
    
    if request.method == "POST" and request.form.get("force_update") == "true":
        # Point 2 Improvement: Fetch real-time data
        lat, lon = claim.get("latitude"), claim.get("longitude")
        if lat and lon and satellite:
            new_ndvi = satellite.fetch_realtime_ndvi(lat, lon)
            if new_ndvi:
                claim["ndvi_mean"] = new_ndvi
                # Optionally sync back to DB or keep in session/dict
                flash(f"Données Sentinel-2 mises à jour : NDVI {new_ndvi:.2f}", "success")
    
    satellite_result = satellite.compute(claim) if satellite else {}
    return render_template("satellite_check.html", claim=claim, satellite=satellite_result)

@claims_bp.route("/claim/<claim_id>/risk-pricing")
def risk_pricing(claim_id):
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return redirect(url_for('auth.login'))

    df = get_all_claims()
    claim_row = df[df["id_agriculteur"] == claim_id]
    if len(claim_row) == 0: return "Sinistre introuvable", 404
    claim = claim_row.iloc[0].to_dict()
    
    satellite_result = satellite.compute(claim) if satellite else {}
    
    pure_premium = compute_pure_premium(claim.get("probability_sinistre", 0), claim.get("montant_indemnisation_tnd", 0))
    technical_premium = compute_technical_premium(pure_premium, satellite_result.get("satellite_score", 0.5))
    
    return render_template("risk_pricing.html", claim=claim, satellite=satellite_result, pure_premium=round(pure_premium, 2), technical_premium=round(technical_premium, 2))

@claims_bp.route("/claim/<claim_id>/recommendation")
def rl_recommendation(claim_id):
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return redirect(url_for('auth.login'))
        
    df = get_all_claims()
    claim_row = df[df["id_agriculteur"] == claim_id]
    if len(claim_row) == 0: return "Claim not found", 404
    claim = claim_row.iloc[0].to_dict()
    
    satellite_result = satellite.compute(claim) if satellite else {}
    
    rl_claim = {
        "probability_sinistre": claim.get("probability_sinistre", 0),
        "montant_indemnisation_tnd": claim.get("montant_indemnisation_tnd", 0),
        "satellite_score": satellite_result.get("satellite_score", 0.5),
        "yield_volatility": claim.get("yield_volatility", 0),
        "score_confiance_dynamique": claim.get("score_confiance_dynamique", 0.5)
    }
    
    rl_result = rl.choose_action(rl_claim)
    return render_template("rl_recommendation.html", claim=claim, satellite=satellite_result, rl=rl_result)

@claims_bp.route("/claim/<claim_id>/decision", methods=["GET", "POST"])
def analyst_decision(claim_id):
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return redirect(url_for('auth.login'))
        
    df = get_all_claims()
    claim_row = df[df["id_agriculteur"] == claim_id]
    if len(claim_row) == 0: return "Claim not found", 404
    claim = claim_row.iloc[0].to_dict()
    
    satellite_result = satellite.compute(claim) if satellite else {}
    
    
    if request.method == "POST":
        decision_code = request.form.get("decision")
        justification = request.form.get("justification", "")
        
        DECISION_LABELS = {'AUTO_PAY': 'Paiement automatique', 'ASK_DOCS': 'Demande de documents', 'REMOTE_CHECK': 'Vérification à distance', 'FIELD_EXPERT': "Expertise terrain"}
        decision_label = DECISION_LABELS.get(decision_code, 'Décidé')
        
        update_claim_status(claim_id, "Traité", decision_label, justification)
        notify_farmer_claim_update(claim_id, decision_label)
        
        # Log decision for monitoring
        try:
            from core.monitoring import monitor
            monitor.log_decision(
                intent="claim_analyst_decision",
                confidence=1.0, # Human decision
                is_fraud=decision_code in ['FIELD_EXPERT', 'ASK_DOCS']
            )
        except Exception as e:
            print(f"[Monitoring Error] {e}")
        
        rl_result = rl.choose_action(claim) # Simplified for confirmed template
        return render_template("decision_confirmed.html", claim=claim, decision=decision_label, justification=justification, rl_recommendation=rl_result["recommended_action_label"])
    
    # Calculate Trust Components for display
    from core.trust_scoring import TrustScoringEngine
    from core.weather_validation import validate_claim_weather
    from core.ndvi_timeseries import analyze_claim_ndvi
    
    # Get Weather Validation
    weather_res = validate_claim_weather(claim)
    
    # Get NDVI Analysis
    ndvi_res = analyze_claim_ndvi(claim)
    
    # Compute Global Confidence Score
    trust_engine = TrustScoringEngine()
    confidence = trust_engine.calculate_confidence_score(claim, weather_res, ndvi_res)
    
    rl_result = rl.choose_action(claim)
    return render_template("analyst_decision.html", claim=claim, satellite=satellite_result, rl=rl_result, confidence=confidence)


@claims_bp.route("/map")
def claims_map():
    """Phase 5: Geographic visualization of claims with Leaflet map."""
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return redirect(url_for('auth.login'))
    
    import json
    
    df = get_all_claims()
    claims = df.to_dict('records')
    
    # Extract unique regions and crops for filters
    regions = sorted(list(set(
        c.get('region') or c.get('gouvernorat') 
        for c in claims 
        if c.get('region') or c.get('gouvernorat')
    )))
    crops = sorted(list(set(
        c.get('culture') for c in claims if c.get('culture')
    )))
    
    # Convert claims to JSON for JavaScript
    claims_json = json.dumps(claims, default=str)
    
    return render_template(
        "claims_map.html",
        claims=claims,
        claims_json=claims_json,
        regions=regions,
        crops=crops
    )

