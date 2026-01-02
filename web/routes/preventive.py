"""
Dashboard Routes for Preventive Risk Module
============================================
Provides web interface for viewing:
- Weather alerts
- NDVI observations
- Preparation scores
- System performance metrics
"""

from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from datetime import datetime, timedelta
import json
import sys
from pathlib import Path

# Add core to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "core"))

from preventive_risk import PreventiveRiskModule, EventType, RiskLevel

preventive_bp = Blueprint('preventive', __name__, url_prefix='/preventive')

# Initialize module
_module = None

def get_module():
    global _module
    if _module is None:
        _module = PreventiveRiskModule()
    return _module


@preventive_bp.route("/")
def prevention_dashboard():
    """Main prevention dashboard."""
    if 'user' not in session:
        return redirect(url_for('auth.login'))
    
    role = session.get('role')
    farmer_id = session.get('farmer_id')
    
    module = get_module()
    
    if role == 'agriculture_client' and farmer_id:
        # Farmer view: their alerts and scores
        data = module.get_farmer_dashboard_data(farmer_id)
        return render_template("preventive/farmer_dashboard.html", 
                               data=data, 
                               farmer_id=farmer_id)
    else:
        # Admin view: system performance
        performance = module.get_system_performance()
        return render_template("preventive/admin_dashboard.html", 
                               performance=performance)


@preventive_bp.route("/alerts")
def alerts_list():
    """View all alerts (admin only)."""
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return redirect(url_for('auth.login'))
    
    module = get_module()
    
    # Get recent alerts from database
    alerts = []
    try:
        import sqlite3
        with sqlite3.connect(module.db.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT * FROM weather_alerts 
                ORDER BY sent_time DESC 
                LIMIT 100
            """).fetchall()
            alerts = [dict(row) for row in rows]
    except Exception as e:
        print(f"Error fetching alerts: {e}")
    
    return render_template("preventive/alerts_list.html", alerts=alerts)


@preventive_bp.route("/scores")
def scores_list():
    """View all preparation scores (admin only)."""
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return redirect(url_for('auth.login'))
    
    module = get_module()
    
    scores = []
    try:
        import sqlite3
        with sqlite3.connect(module.db.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT * FROM preparation_scores 
                ORDER BY computed_at DESC 
                LIMIT 100
            """).fetchall()
            scores = [dict(row) for row in rows]
    except Exception as e:
        print(f"Error fetching scores: {e}")
    
    return render_template("preventive/scores_list.html", scores=scores)


@preventive_bp.route("/my-alerts")
def my_alerts():
    """Farmer's alerts and scores."""
    if 'user' not in session:
        return redirect(url_for('auth.login'))
    
    farmer_id = session.get('farmer_id')
    if not farmer_id:
        return redirect(url_for('claims.index'))
    
    module = get_module()
    data = module.get_farmer_dashboard_data(farmer_id)
    
    return render_template("preventive/my_alerts.html", data=data, farmer_id=farmer_id)


# =============================================================
# API ENDPOINTS
# =============================================================

@preventive_bp.route("/api/forecast/<region>")
def api_get_forecast(region):
    """Get weather forecast for a region."""
    if 'user' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    try:
        from weather_forecast import get_weather_service
        
        # Tunisia region approximate coordinates
        coords = {
            "Sfax": (34.7, 10.8),
            "Tunis": (36.8, 10.2),
            "Sousse": (35.8, 10.6),
            "Kairouan": (35.7, 10.1),
            "Gabès": (33.9, 10.1),
            "Bizerte": (37.3, 9.9),
            "Béja": (36.7, 9.2),
        }
        
        lat, lon = coords.get(region, (34.0, 9.0))
        
        service = get_weather_service()
        forecast = service.get_forecast(lat, lon, region)
        
        return jsonify({
            "location": forecast.location_name,
            "temperature": forecast.temperature_c,
            "humidity": forecast.humidity_percent,
            "wind": forecast.wind_speed_kmh,
            "provider": forecast.provider,
            "risks": [
                {
                    "type": r.event_type,
                    "level": r.risk_level,
                    "probability": r.probability,
                    "time": r.forecast_time.isoformat(),
                    "alert_recommended": service.should_send_alert(r)
                }
                for r in forecast.risks
            ]
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@preventive_bp.route("/api/send-alert", methods=["POST"])
def api_send_alert():
    """Send a preventive alert (admin only)."""
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.json
    
    try:
        module = get_module()
        
        alert = module.send_weather_alert(
            parcel_id=data.get("parcel_id", "UNKNOWN"),
            farmer_id=data.get("farmer_id", "UNKNOWN"),
            event_type=data.get("event_type", "storm"),
            risk_level=data.get("risk_level", "moderate"),
            forecast_time=datetime.fromisoformat(data.get("forecast_time", datetime.now().isoformat())),
            region=data.get("region", ""),
            crop_type=data.get("crop_type", ""),
            forecast_confidence=data.get("confidence", 0.7)
        )
        
        return jsonify({
            "success": True,
            "alert_id": alert.alert_id,
            "message": f"Alert sent to {alert.farmer_id}"
        })
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@preventive_bp.route("/api/performance")
def api_performance():
    """Get system performance metrics."""
    if 'user' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    module = get_module()
    performance = module.get_system_performance()
    
    return jsonify(performance)


@preventive_bp.route("/api/farmer/<farmer_id>")
def api_farmer_data(farmer_id):
    """Get farmer's preventive risk data."""
    if 'user' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    # Security: farmers can only see their own data
    if session.get('role') == 'agriculture_client':
        if session.get('farmer_id') != farmer_id:
            return jsonify({"error": "Forbidden"}), 403
    
    module = get_module()
    data = module.get_farmer_dashboard_data(farmer_id)
    
    return jsonify(data)


@preventive_bp.route("/simulation")
def simulation_dashboard():
    """Interactive What-If Simulation Dashboard."""
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return redirect(url_for('auth.login'))
        
    return render_template("preventive/simulation_dashboard.html")

@preventive_bp.route("/api/simulate-scenario", methods=["POST"])
def api_simulate_scenario():
    """Run a simulation scenario with dynamic parameters."""
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return jsonify({"error": "Unauthorized"}), 401
    
    raw_data = request.get_json(silent=True)
    data = raw_data if raw_data is not None else {}
    
    try:
        module = get_module()
        
        # Dynamic inputs
        event_type = data.get("event_type", "hail")
        risk_level = data.get("risk_level", "high")
        region = data.get("region", "Sfax")
        crop_type = data.get("crop_type", "Olives")
        
        # Create a sample alert
        forecast_time = datetime.now() + timedelta(hours=36)
        alert = module.send_weather_alert(
            parcel_id="DEMO-SIMULATION",
            farmer_id="SIMULATED-FARMER",
            event_type=event_type,
            risk_level=risk_level,
            forecast_time=forecast_time,
            region=region,
            crop_type=crop_type,
            forecast_confidence=0.85
        )
        
        # Dynamic Valuation Logic
        base_values = {
            "Datte": 25000,
            "Vigne": 18000,
            "Agrumes": 15000,
            "Olivier": 12000,
            "Tomate": 20000,
            "Pomme de Terre": 14000,
            "Blé Dur": 4000,
            "Blé Tendre": 3500,
            "Orge": 2500,
            "Triticale": 2800,
            "Avoine": 2200
        }
        
        base_val = base_values.get(crop_type, 10000)

        # Risk multipliers (Percentage of crop lost)
        risk_map = {
            "high": 0.60,      # 60% loss
            "moderate": 0.25,  # 25% loss
            "low": 0.05        # 5% loss
        }
        loss_pct = risk_map.get(risk_level, 0.1)
        
        # Event specific multipliers
        if event_type in ["hail", "fire", "flood"]:
             loss_pct *= 1.2  # Acute events are more destructive to yield
        elif event_type == "drought":
             loss_pct *= 0.8  # Drought is slower, partial recovery possible
        
        # Cap loss at 100%
        loss_pct = min(1.0, loss_pct)

        # Calculate Payout (Simulating 5 Hectares average)
        est_payout = int(base_val * 5 * loss_pct)
        
        # Simulate NDVI Drop
        # High loss = High NDVI drop
        ndvi_drop_target = loss_pct * 0.9 # NDVI drops slightly less than yield loss
        
        ndvi_base = 0.75
        ndvi_final = ndvi_base * (1 - ndvi_drop_target)
        
        # Generate mock time series for validator
        ndvi_before = [ndvi_base + (i*0.01) for i in range(3)]
        ndvi_after = [ndvi_final + (i*0.01) for i in range(3)]
        
        alert_updated, observation, score = module.validate_alert_with_ndvi(
            alert.alert_id, ndvi_before, ndvi_after
        )
        
        # Simulate Impacted Parcels for Sandbox
        affected_count = int(12 * loss_pct * (1.5 if risk_level == "high" else 0.5))
        affected_count = max(1, min(10, affected_count)) # Cap between 1 and 10
        
        impacted_parcels = []
        for i in range(affected_count):
            # Variance in payout per parcel
            p_loss = int(est_payout * (0.8 + (i * 0.05)))
            impacted_parcels.append({
                "id": f"P-{str(i+100).zfill(3)}",
                "farmer": f"Exploitant {chr(65+i)}", 
                "status": "Critique" if risk_level == "high" else "A Risque",
                "loss": f"{p_loss:,} TND"
            })

        return jsonify({
            "success": True,
            "scenario": {
                "alert_id": alert.alert_id,
                "event_type": alert.event_type.value,
                "risk_level": alert.risk_level.value,
                "region": region,
                "crop": crop_type,
                "anticipation_hours": alert.anticipation_hours(),
                "ndvi_drop_percent": observation.ndvi_drop_percent,
                "impact_confirmed": observation.impact_confirmed,
                "impact_severity": round(float(loss_pct), 2),
                "impact_label": calculate_severity_label(loss_pct),
                "preparation_score": score.score,
                "score_category": score.score_category,
                "explanation": f"Simulation {event_type} ({risk_level}) sur {crop_type}: Pertes estimées {loss_pct*100:.1f}%.",
                "estimated_payout": est_payout,
                "impacted_parcels": impacted_parcels
            }
        })

    except Exception as e:
        import traceback
        print(f"[Simulation Error] {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            "success": False, 
            "error": f"Erreur système: {str(e)}"
        }), 200 # Return 200 to prevent default browser/proxy HTML error pages


def calculate_severity_label(pct):
    if pct > 0.5: return "CATASTROPHIQUE"
    if pct > 0.3: return "SÉVÈRE"
    if pct > 0.1: return "MODÉRÉ"
    return "MINEUR"
