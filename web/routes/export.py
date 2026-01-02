import io
import csv
import uuid
from datetime import datetime
from flask import Blueprint, render_template, make_response, current_app, session, redirect, url_for
from xhtml2pdf import pisa
import pandas as pd
from app_state import get_db

export_bp = Blueprint('export', __name__, url_prefix='/export')

@export_bp.route("/pdf/<claim_id>")
def export_pdf(claim_id):
    """Generates a Proof of Loss PDF report for a specific claim."""
    if 'user' not in session:
        return redirect(url_for('auth.login'))
        
    df = get_db()
    # Find claim by id_agriculteur
    claim_row = df[df['id_agriculteur'] == claim_id]
    
    if claim_row.empty:
        return "Claim not found", 404
        
    claim = claim_row.iloc[0].to_dict()
    
    # Enrichment for the report (simulation of detail data)
    trust_score = claim.get('probability_sinistre', 0.85)
    
    # Mock NDVI verification data
    ndvi = {
        'pre': 0.76,
        'post': 0.42,
        'variation': -44.7
    } if claim.get('probability_sinistre', 0) > 0.6 else None
    
    # Mock Weather Details
    weather_details = "Vitesse vent: 92km/h | Pluie (24h): 45mm" if 'tempête' in str(claim.get('type_sinistre', '')).lower() else "Stress hydrique sévère (30j sans pluie)"

    html = render_template('export/report_template.html', 
                           claim=claim,
                           trust_score=trust_score,
                           ndvi=ndvi,
                           weather_details=weather_details,
                           audit_id=str(uuid.uuid4())[:13].upper(),
                           timestamp=datetime.now().strftime("%d/%m/%Y %H:%M"))
    
    # Create PDF
    output = io.BytesIO()
    pisa_status = pisa.CreatePDF(io.StringIO(html), dest=output)
    
    if pisa_status.err:
        return "Error generating PDF", 500
        
    pdf_content = output.getvalue()
    output.close()
    
    response = make_response(pdf_content)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename=AgriTrust_Report_{claim_id}.pdf'
    
    return response

@export_bp.route("/csv")
def export_csv():
    """Exports all claims data in CSV format for admin analysis."""
    if 'user' not in session or session.get('role') != 'insurance_employee':
        return redirect(url_for('auth.login'))
        
    df = get_db()
    
    # Filter columns for export as requested
    # Columns: ID, Date, Region, Crop, Event Type, Weather Data, Trust Score, Status.
    export_cols = {
        'id_agriculteur': 'ID',
        'date_sinistre': 'Date',
        'region': 'Region',
        'culture': 'Culture',
        'type_sinistre': 'Type_Evenement',
        'probability_sinistre': 'Trust_Score',
        'statut': 'Statut'
    }
    
    # Filter to only existing columns in df
    available_cols = [c for c in export_cols.keys() if c in df.columns]
    df_export = df[available_cols].rename(columns=export_cols)
    
    output = io.StringIO()
    df_export.to_csv(output, index=False, encoding='utf-8-sig')
    
    response = make_response(output.getvalue())
    response.headers['Content-Type'] = 'text/csv'
    response.headers['Content-Disposition'] = 'attachment; filename=agritrust_export_2026.csv'
    
    return response
