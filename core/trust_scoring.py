"""
PHASE 7.2: Trust Scoring Engine & Data Schemas
==============================================
Implements the core logic for the Global Confidence Score and Audit Logging.
Functions as the "Truth Synthesizer" for the platform.
"""

from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Dict, List, Optional
import hashlib
import json
import uuid

# ==========================================
# 1. DATA SCHEMAS
# ==========================================

@dataclass
class ConfidenceScore:
    """
    Synthesized 'Trust Score' for a claim.
    Values range from 0.0 to 1.0.
    """
    claim_id: str
    total_score: float
    
    # Component Scores
    weather_score: float        # Consistency with meteorological data
    ndvi_score: float           # Consistency with satellite vegetation drop
    historical_score: float     # Consistency with regional history
    
    # Advanced Reality Loop
    control_zone_diff: float    # Difference vs neighboring non-declared parcels
    
    # Metadata
    confidence_level: str       # "LOW", "MEDIUM", "HIGH"
    explanation: str            # Natural language explanation
    calculation_version: str = "v1.0"
    created_at: str = datetime.now().isoformat()

@dataclass
class AuditLog:
    """
    Immutable record of AI triggers and decisions.
    Ensures explainability and legal defense.
    """
    id: str
    timestamp: str
    trigger_type: str           # ALERT, TRUST_CALC, HUMAN_DECISION
    entity_id: str              # ID of Claim, Alert, or User
    inputs_hash: str            # SHA256 of inputs for integrity
    model_version: str
    decision_metadata: str      # JSON string of context
    
    @staticmethod
    def create(trigger_type: str, entity_id: str, inputs: Dict, metadata: Dict, model_v: str = "1.0"):
        # Create unique hash of inputs
        input_str = json.dumps(inputs, sort_keys=True)
        input_hash = hashlib.sha256(input_str.encode()).hexdigest()
        
        return AuditLog(
            id=str(uuid.uuid4()),
            timestamp=datetime.now().isoformat(),
            trigger_type=trigger_type,
            entity_id=entity_id,
            inputs_hash=input_hash,
            model_version=model_v,
            decision_metadata=json.dumps(metadata)
        )

# ==========================================
# 2. CORE LOGIC (TRUST ALGORITHM)
# ==========================================

class TrustScoringEngine:
    """
    The 'Trust Engine' that synthesizes data into a single score.
    """
    
    # Weights for the composite score algorithm
    WEIGHTS = {
        "weather": 0.45,  # High reliability
        "ndvi": 0.35,     # Medium/High reliability
        "history": 0.10,  # Context
        "control": 0.10   # Advanced validation
    }
    
    def calculate_confidence_score(
        self, 
        claim: Dict, 
        weather_data: Dict, 
        ndvi_analysis: Dict, 
        control_zone_analysis: Optional[Dict] = None
    ) -> ConfidenceScore:
        """
        Calculate the Global Confidence Score (0-100%).
        
        Logic:
        - Weather consistency is primary.
        - NDVI drop confirms physical impact.
        - Control zone comparison validates event localization.
        """
        
        # 1. Extract component scores
        w_score = float(weather_data.get("consistency_score", 0.5))
        n_score = float(ndvi_analysis.get("temporal_risk_score", 0.5)) 
        # Note: risk_score in NDVI module usually means 'risk of fraud' (higher=bad).
        # We need 'consistency/truth' (higher=good).
        # Assuming we invert or map it correctly. 
        # For this prototype, let's assume ndvi_analysis returns a 'consistency' metric directly 
        # OR we interpret 'risk_score' (0=good, 1=bad) as consistency = 1 - risk.
        if "consistency_score" in ndvi_analysis:
            n_score = ndvi_analysis["consistency_score"]
        else:
            # Fallback mapping if using legacy module
            n_score = 1.0 - ndvi_analysis.get("temporal_risk_score", 0.5)
            
        h_score = self._evaluate_historical_consistency(claim)
        
        c_score = 0.5
        if control_zone_analysis:
            c_score = control_zone_analysis.get("similarity_score", 0.5)
            
        # 2. Calculate Weighted Average
        total = (
            w_score * self.WEIGHTS["weather"] +
            n_score * self.WEIGHTS["ndvi"] +
            h_score * self.WEIGHTS["history"] +
            c_score * self.WEIGHTS["control"]
        )
        
        # 3. Determine Level
        if total >= 0.8:
            level = "HIGH"
        elif total >= 0.5:
            level = "MEDIUM"
        else:
            level = "LOW"
            
        # 4. Generate Explainability Text
        explanation = self._generate_explanation(w_score, n_score, total)
        
        return ConfidenceScore(
            claim_id=claim.get("id", "unknown"),
            total_score=round(total, 3),
            weather_score=w_score,
            ndvi_score=n_score,
            historical_score=h_score,
            control_zone_diff=0.0, # Placeholder
            confidence_level=level,
            explanation=explanation
        )
    
    def _evaluate_historical_consistency(self, claim: Dict) -> float:
        """
        Check if claimed event matches regional history.
        (Pseudo-code logic)
        """
        # Logic: If 'Hail' claimed in 'July' in 'Tunis', check historical frequency.
        # For prototype, return baseline.
        return 0.7 

    def _generate_explanation(self, w_score: float, n_score: float, total: float) -> str:
        """
        Generate natural language explanation for the score.
        """
        parts = []
        if w_score > 0.8:
            parts.append("Météo favorable")
        elif w_score < 0.3:
            parts.append("Météo incohérente")
            
        if n_score > 0.8:
            parts.append("Impact végétation visible")
        elif n_score < 0.3:
            parts.append("Aucun impact végétation détecté")
            
        base = f"Indice de confiance {total:.0%}. "
        return base + " | ".join(parts)

