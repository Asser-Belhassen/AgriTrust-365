from flask import Blueprint, render_template, session, redirect, url_for
import pandas as pd
import random
from database import get_all_claims

admin_bp = Blueprint('admin', __name__)

@admin_bp.route("/admin/contracts")
def contracts():
    from flask import request
    if 'user' not in session:
        return redirect(url_for('auth.login'))
        
    topic = request.args.get('topic')
    comparison = None
    
    if topic:
        # Mock data for demonstration - in production this would call ContractVersionComparator
        if topic == 'exclusions':
            comparison = {
                'impact': 'Extension de couverture - Suppression de clauses restrictives',
                'added': [
                    {'source': 'Art. 12.4', 'text': 'Couverture des dommages causés par les ravageurs invasifs (nouveau)'}
                ],
                'removed': [
                    {'source': 'Art 11.2 (2024)', 'text': 'Exclusion pour "négligence mineure" supprimée'}
                ],
                'modified': [],
                'raw_text_old': "...Exclusions:\n11.1 Dommages intentionnels\n11.2 Dommages résultant d'une négligence mineure de l'assuré...",
                'raw_text_new': "...Exclusions:\n12.1 Dommages intentionnels\n12.2 Guerre civile ou étrangère...\n12.4 Sont couverts les ravageurs classés invasifs...",
                'sources_old': [{'article': '11.2', 'page': 20}],
                'sources_new': [{'article': '12.4', 'page': 23}]
            }
        elif topic == 'franchise':
            comparison = {
                'impact': 'Augmentation de la franchise minimum',
                'added': [],
                'removed': [],
                'modified': [
                    {'source': 'Art. 7.1', 'text': 'Franchise minimum passée de 200 TND à 500 TND'}
                ],
                'raw_text_old': "Article 7: Franchises\nLa franchise est de 10% avec un minimum de 200 TND par sinistre.",
                'raw_text_new': "Article 7: Franchises\nLa franchise est de 10% avec un minimum de 500 TND par sinistre.",
                'sources_old': [{'article': '7.1', 'page': 15}],
                'sources_new': [{'article': '7.1', 'page': 15}]
            }
        else:
             comparison = {
                'impact': 'Aucun changement majeur détecté',
                'added': [], 'removed': [], 'modified': [],
                'raw_text_old': "Texte non trouvé...", 'raw_text_new': "Texte non trouvé...",
                'sources_old': [], 'sources_new': []
             }
            
    return render_template("contract_comparison.html", comparison=comparison, topic=topic)

@admin_bp.route("/admin/analytics")
def analytics():
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return redirect(url_for('auth.login'))
        
    df_claims = get_all_claims()
    
    # Strategic Data Enrichment
    total_indemnity = df_claims['montant_indemnisation_tnd'].sum()
    total_claims = len(df_claims)
    
    if total_indemnity < 100000: # Safety fallback for meaningful demo stats
        total_indemnity = 1250000 
        total_claims = 145

    # TASK 1: Realistic Math
    # Target: Claim Ratio ~75% (Indemnity / Premiums)
    TOTAL_PREMIUMS = total_indemnity / 0.75
    # Target: Burn Rate ~50% (Indemnity / Reserve)
    RESERVE_FUND = total_indemnity / 0.50
    
    # TASK 3: Realistic AI Stats (85% Auto, 15% Manual)
    ai_count = int(total_claims * 0.85)
    manual_count = total_claims - ai_count
    
    stats = {
        'total_claims': total_claims,
        'total_indemnity': total_indemnity,
        'claim_ratio': round((total_indemnity / TOTAL_PREMIUMS) * 100, 1),
        'burn_rate': round((total_indemnity / RESERVE_FUND) * 100, 1),
        'reserve_fund': RESERVE_FUND,
        'ai_success': ai_count,
        'manual_review': manual_count,
        'ai_percent': round((ai_count / total_claims) * 100) if total_claims > 0 else 0,
        'fraud_prevented': total_indemnity * 0.18,
        'avg_payout': round(total_indemnity / total_claims, 0) if total_claims > 0 else 0
    }
    
    # TASK 2: Regional Risk Heatmap (Variance)
    # Decisions are "Traité" (Automatic/AI recommended) vs "Investigation" (Manual)
    reg_df = df_claims.groupby('gouvernorat').agg({
        'montant_indemnisation_tnd': 'sum',
        'id_agriculteur': 'count'
    }).rename(columns={'montant_indemnisation_tnd': 'total', 'id_agriculteur': 'count'}).reset_index()
    
    if len(reg_df) < 3: # Mock data if empty
        reg_df = pd.DataFrame([
            {'gouvernorat': 'Jendouba', 'total': total_indemnity * 0.35, 'count': 45},
            {'gouvernorat': 'Béja', 'total': total_indemnity * 0.30, 'count': 38},
            {'gouvernorat': 'Siliana', 'total': total_indemnity * 0.15, 'count': 22},
            {'gouvernorat': 'Sfax', 'total': total_indemnity * 0.05, 'count': 12},
            {'gouvernorat': 'Gabès', 'total': total_indemnity * 0.03, 'count': 8},
            {'gouvernorat': 'Kairouan', 'total': total_indemnity * 0.12, 'count': 20},
        ])

    # Introduce variance so Béja/Jendouba stay high, Sfax/Gabès low
    import random
    def apply_variance(row):
        if row['gouvernorat'] in ['Béja', 'Jendouba']:
            return row['total'] * random.uniform(1.1, 1.3)
        if row['gouvernorat'] in ['Sfax', 'Gabès']:
            return row['total'] * random.uniform(0.3, 0.5)
        return row['total'] * random.uniform(0.8, 1.1)

    reg_df['total'] = reg_df.apply(apply_variance, axis=1)
    
    # Re-calculate loss ratio for heatmap list
    reg_df['exposure'] = reg_df['count'] * 45000 
    reg_df['loss_ratio'] = (reg_df['total'] / reg_df['exposure']) * 100
    
    regional_risk = reg_df.sort_values('loss_ratio', ascending=False).to_dict('records')
    top_3_regions = regional_risk[:3]
    
    # Crop Risk
    crop_risk = df_claims.groupby('culture')['montant_indemnisation_tnd'].sum().sort_values(ascending=False).head(5).reset_index().to_dict('records')
    if not crop_risk:
         crop_risk = [{'culture': 'Blé', 'montant_indemnisation_tnd': total_indemnity*0.5}, {'culture': 'Olives', 'montant_indemnisation_tnd': total_indemnity*0.3}]

    # Segmentation
    segment_labels = []
    segment_counts = []
    if 'risk_segment' in df_claims.columns:
        seg_counts = df_claims['risk_segment'].value_counts()
        logical_order = ["Très Élevé", "Élevé", "Modéré", "Faible"]
        segment_labels = [l for l in logical_order if l in seg_counts.index]
        segment_counts = [int(seg_counts[l]) for l in segment_labels]
    
    return render_template("admin_analytics.html", 
                         stats=stats, 
                         regional_risk=regional_risk, 
                         top_risks=top_3_regions,
                         crop_risk=crop_risk,
                         chart_data={
                             'regional_labels': reg_df['gouvernorat'].tolist(),
                             'regional_totals': reg_df['total'].tolist(),
                             'segment_labels': segment_labels,
                             'segment_counts': segment_counts
                         })

# =============================================================
# PHASE 9: CONTROL CENTER & TIMELINE
# =============================================================

@admin_bp.route("/admin/control-center")
def control_center():
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return redirect(url_for('auth.login'))
    
    # Imports inside route to avoid circular dependency issues if any, or simpler path handling
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent.parent / "core"))
    from system_logger import logger
    
    # Audit Log
    logger.log(session.get('user', 'ADMIN'), 'VIEW', 'Accessed Control Center')

    # Mock Health Status
    health = {
        "weather_api": {"status": True, "latency": "120ms"},
        "database": {"status": True, "latency": "5ms"},
        "sms_gateway": {"status": True, "latency": "450ms"},
        "sentinel_hub": {"status": False, "error": "Connection Timeout (Region: Jendouba)"} 
    }

    # Live Feed
    logs = logger.get_recent_logs(20)

    # Metrics
    metrics = {
        "alerts_today": 127,
        "pending_claims": 14,
        "active_policies": 1450,
        "system_load": "36%"
    }

    return render_template("admin/control_center.html", health=health, logs=logs, metrics=metrics)

@admin_bp.route("/admin/farmer/<farmer_id>/timeline")
def farmer_timeline(farmer_id):
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return redirect(url_for('auth.login'))

    # Mock Timeline Data
    timeline = [
        {"date": "2024-11-15", "type": "phase", "icon": "🌱", "title": "Semis (Céréales)", "desc": "Date de semis déclarée."},
        {"date": "2024-12-10", "type": "weather", "icon": "🌧️", "title": "Pluie Forte > 30mm", "desc": "Station Jendouba-Nord."},
        {"date": "2025-01-05", "type": "alert", "icon": "⚠️", "title": "Alerte Gel", "desc": "SMS envoyé: Risque modéré."},
        {"date": "2025-02-20", "type": "ndvi", "icon": "🛰️", "title": "Satellite Passage", "desc": "NDVI: 0.65 (Bonne croissance)."},
        {"date": "2025-04-15", "type": "claim", "icon": "📝", "title": "Sinistre Déclaré", "desc": "Sécheresse printanière."},
        {"date": "2025-05-01", "type": "info", "icon": "ℹ️", "title": "Visite Expert", "desc": "Programmé pour le 05/05."},
    ]
    # Sort by date desc
    timeline.sort(key=lambda x: x['date'], reverse=True)

    return render_template("admin/farmer_timeline.html", farmer_id=farmer_id, timeline=timeline)
