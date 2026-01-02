"""
PHASE 4.2: NDVI Time-Series Analysis
=====================================
Transforms single NDVI value into temporal analysis.
Uses statistical/signal-based methods for anomaly detection.
Fully explainable to agronomists.
"""

import json
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict


@dataclass
class NDVITimeSeriesSchema:
    """
    Schema for NDVI time series data.
    Stores 3 months of NDVI observations.
    """
    parcel_id: str
    timestamps: List[str]  # ISO format dates
    ndvi_values: List[float]  # Corresponding NDVI values
    source: str = "sentinel-2"
    resolution_days: int = 5  # Typical Sentinel-2 revisit
    

@dataclass
class NDVITemporalFeatures:
    """
    Extracted temporal features from NDVI time series.
    All features are designed to be explainable.
    """
    # Basic statistics
    mean_ndvi: float
    std_ndvi: float
    min_ndvi: float
    max_ndvi: float
    
    # Trend features
    growth_slope: float  # Linear regression slope
    slope_significance: str  # 'increasing', 'decreasing', 'stable'
    
    # Anomaly features
    sudden_drop_detected: bool
    sudden_drop_magnitude: float
    sudden_drop_date: Optional[str]
    
    recovery_speed: float  # How fast NDVI recovers after drop
    recovery_assessment: str  # 'normal', 'abnormally_fast', 'abnormally_slow', 'none'
    
    flat_curve_detected: bool  # Abnormally constant NDVI
    flat_duration_days: int
    
    # Overall risk indicators
    temporal_risk_score: float  # 0-1
    anomaly_flags: List[str]
    explanation: str


class NDVITimeSeriesAnalyzer:
    """
    Analyzes NDVI time series for agricultural insurance validation.
    
    Key capabilities:
    1. Growth slope analysis
    2. Sudden drop detection
    3. Recovery pattern analysis
    4. Flat curve detection (potential falsification)
    """
    
    # Thresholds (configurable)
    DROP_THRESHOLD = -0.15  # NDVI drop considered significant
    FLAT_VARIANCE_THRESHOLD = 0.005  # Variance below = suspiciously flat
    FAST_RECOVERY_THRESHOLD = 0.1  # NDVI recovery per week considered abnormal
    MIN_OBSERVATIONS = 5  # Minimum data points for analysis
    
    def __init__(self):
        pass
    
    def analyze(self, timeseries: NDVITimeSeriesSchema) -> NDVITemporalFeatures:
        """
        Main analysis entry point.
        
        Args:
            timeseries: NDVI time series data
            
        Returns:
            NDVITemporalFeatures with all computed indicators
        """
        values = np.array(timeseries.ndvi_values)
        timestamps = [datetime.fromisoformat(ts) for ts in timeseries.timestamps]
        
        if len(values) < self.MIN_OBSERVATIONS:
            return self._insufficient_data_result()
        
        # Compute all features
        basic_stats = self._compute_basic_stats(values)
        trend = self._analyze_trend(values, timestamps)
        drops = self._detect_sudden_drops(values, timestamps)
        recovery = self._analyze_recovery(values, timestamps, drops)
        flat = self._detect_flat_curve(values)
        
        # Aggregate into risk score and flags
        risk_score, flags, explanation = self._compute_risk_indicators(
            basic_stats, trend, drops, recovery, flat
        )
        
        return NDVITemporalFeatures(
            # Basic stats
            mean_ndvi=basic_stats["mean"],
            std_ndvi=basic_stats["std"],
            min_ndvi=basic_stats["min"],
            max_ndvi=basic_stats["max"],
            # Trend
            growth_slope=trend["slope"],
            slope_significance=trend["significance"],
            # Drops
            sudden_drop_detected=drops["detected"],
            sudden_drop_magnitude=drops["magnitude"],
            sudden_drop_date=drops["date"],
            # Recovery
            recovery_speed=recovery["speed"],
            recovery_assessment=recovery["assessment"],
            # Flat
            flat_curve_detected=flat["detected"],
            flat_duration_days=flat["duration"],
            # Risk
            temporal_risk_score=risk_score,
            anomaly_flags=flags,
            explanation=explanation
        )
    
    def _compute_basic_stats(self, values: np.ndarray) -> Dict:
        """Compute basic NDVI statistics."""
        return {
            "mean": float(np.mean(values)),
            "std": float(np.std(values)),
            "min": float(np.min(values)),
            "max": float(np.max(values))
        }
    
    def _analyze_trend(self, values: np.ndarray, timestamps: List[datetime]) -> Dict:
        """
        Compute linear growth trend.
        Uses simple linear regression.
        """
        # Convert timestamps to numerical (days from start)
        days = np.array([(ts - timestamps[0]).days for ts in timestamps], dtype=float)
        
        # Linear regression
        if len(days) > 1:
            coeffs = np.polyfit(days, values, 1)
            slope = coeffs[0]
        else:
            slope = 0.0
        
        # Classify significance
        if slope > 0.005:
            significance = "increasing"
        elif slope < -0.005:
            significance = "decreasing"
        else:
            significance = "stable"
        
        return {
            "slope": float(slope),
            "significance": significance
        }
    
    def _detect_sudden_drops(self, values: np.ndarray, timestamps: List[datetime]) -> Dict:
        """
        Detect sudden drops in NDVI that could indicate damage.
        """
        detected = False
        magnitude = 0.0
        drop_date = None
        
        # Look for consecutive drops
        for i in range(1, len(values)):
            diff = values[i] - values[i-1]
            if diff < self.DROP_THRESHOLD:
                detected = True
                if abs(diff) > abs(magnitude):
                    magnitude = diff
                    drop_date = timestamps[i].isoformat()
        
        return {
            "detected": detected,
            "magnitude": float(magnitude),
            "date": drop_date
        }
    
    def _analyze_recovery(self, values: np.ndarray, timestamps: List[datetime], 
                          drops: Dict) -> Dict:
        """
        Analyze recovery pattern after a drop.
        """
        if not drops["detected"]:
            return {
                "speed": 0.0,
                "assessment": "none"
            }
        
        # Find the drop point
        drop_idx = None
        for i in range(1, len(values)):
            if timestamps[i].isoformat() == drops["date"]:
                drop_idx = i
                break
        
        if drop_idx is None or drop_idx >= len(values) - 1:
            return {
                "speed": 0.0,
                "assessment": "insufficient_data"
            }
        
        # Analyze post-drop values
        post_drop = values[drop_idx:]
        post_times = timestamps[drop_idx:]
        
        if len(post_drop) < 2:
            return {
                "speed": 0.0,
                "assessment": "insufficient_data"
            }
        
        # Calculate recovery slope
        days = np.array([(ts - post_times[0]).days for ts in post_times], dtype=float)
        if days[-1] > 0:
            recovery_slope = (post_drop[-1] - post_drop[0]) / (days[-1] / 7)  # Per week
        else:
            recovery_slope = 0.0
        
        # Assess recovery
        if recovery_slope > self.FAST_RECOVERY_THRESHOLD:
            assessment = "abnormally_fast"
        elif recovery_slope > 0.02:
            assessment = "normal"
        elif recovery_slope < -0.02:
            assessment = "continuing_decline"
        else:
            assessment = "abnormally_slow"
        
        return {
            "speed": float(recovery_slope),
            "assessment": assessment
        }
    
    def _detect_flat_curve(self, values: np.ndarray) -> Dict:
        """
        Detect abnormally flat NDVI curves.
        Could indicate falsified or missing data.
        """
        variance = np.var(values)
        
        if variance < self.FLAT_VARIANCE_THRESHOLD:
            # Estimate duration (all data is flat if variance is very low)
            return {
                "detected": True,
                "duration": len(values) * 5  # Assuming 5-day intervals
            }
        
        # Look for flat segments
        window_size = 4
        max_flat_duration = 0
        
        for i in range(len(values) - window_size):
            window = values[i:i + window_size]
            if np.var(window) < self.FLAT_VARIANCE_THRESHOLD:
                max_flat_duration = max(max_flat_duration, window_size * 5)
        
        return {
            "detected": max_flat_duration > 15,  # More than 15 days flat
            "duration": max_flat_duration
        }
    
    def _compute_risk_indicators(self, basic: Dict, trend: Dict, drops: Dict,
                                  recovery: Dict, flat: Dict) -> Tuple[float, List[str], str]:
        """
        Aggregate all analyses into risk score and explanation.
        """
        risk_score = 0.0
        flags = []
        explanations = []
        
        # Check for inconsistencies that suggest fraud
        
        # 1. Abnormally fast recovery (claimed damage but NDVI recovered quickly)
        if recovery["assessment"] == "abnormally_fast":
            risk_score += 0.35
            flags.append("FAST_RECOVERY")
            explanations.append(
                f"Récupération anormalement rapide du NDVI ({recovery['speed']:.3f}/semaine) après "
                f"la baisse du {drops['date']}"
            )
        
        # 2. Flat curve (possible data manipulation)
        if flat["detected"]:
            risk_score += 0.25
            flags.append("FLAT_CURVE")
            explanations.append(
                f"Courbe NDVI anormalement plate pendant {flat['duration']} jours "
                f"(variance très faible)"
            )
        
        # 3. No drop despite claimed damage
        if not drops["detected"] and basic["min"] > 0.4:
            risk_score += 0.2
            flags.append("NO_VISIBLE_DAMAGE")
            explanations.append(
                "Aucune baisse significative du NDVI détectée dans la série temporelle "
                f"(minimum observé: {basic['min']:.2f})"
            )
        
        # 4. Continuing decline (genuine ongoing damage)
        if recovery["assessment"] == "continuing_decline":
            risk_score -= 0.1  # More likely genuine
            explanations.append(
                "La végétation continue de décliner, cohérent avec un sinistre réel"
            )
        
        # 5. Very low mean NDVI (likely genuine damage)
        if basic["mean"] < 0.25:
            risk_score -= 0.15
            explanations.append(
                f"NDVI moyen très faible ({basic['mean']:.2f}), indicatif de dommages réels"
            )
        
        # Normalize risk score to [0, 1]
        risk_score = max(0.0, min(1.0, risk_score + 0.3))  # Base offset
        
        # Build final explanation
        if not explanations:
            explanation = "Analyse temporelle du NDVI: aucune anomalie significative détectée."
        else:
            explanation = "Analyse temporelle du NDVI: " + " | ".join(explanations)
        
        return risk_score, flags, explanation
    
    def _insufficient_data_result(self) -> NDVITemporalFeatures:
        """Return when insufficient data available."""
        return NDVITemporalFeatures(
            mean_ndvi=0.0,
            std_ndvi=0.0,
            min_ndvi=0.0,
            max_ndvi=0.0,
            growth_slope=0.0,
            slope_significance="unknown",
            sudden_drop_detected=False,
            sudden_drop_magnitude=0.0,
            sudden_drop_date=None,
            recovery_speed=0.0,
            recovery_assessment="insufficient_data",
            flat_curve_detected=False,
            flat_duration_days=0,
            temporal_risk_score=0.5,  # Neutral
            anomaly_flags=["INSUFFICIENT_DATA"],
            explanation="Données insuffisantes pour l'analyse temporelle (minimum 5 observations requises)"
        )


def simulate_ndvi_timeseries(
    parcel_id: str,
    base_ndvi: float = 0.6,
    damage_occurred: bool = False,
    damage_date_offset: int = 30,  # Days before now
    recovery_type: str = "normal"  # 'normal', 'fast', 'slow', 'none'
) -> NDVITimeSeriesSchema:
    """
    Generate simulated NDVI time series for testing.
    
    In production, this would be replaced by actual Sentinel-2 API calls.
    """
    # Generate 3 months of data (every 5 days)
    end_date = datetime.now()
    start_date = end_date - timedelta(days=90)
    
    timestamps = []
    current = start_date
    while current <= end_date:
        timestamps.append(current.isoformat())
        current += timedelta(days=5)
    
    n_points = len(timestamps)
    
    # Generate base NDVI with natural variation
    np.random.seed(hash(parcel_id) % 2**32)
    values = base_ndvi + np.random.normal(0, 0.03, n_points)
    
    # Add seasonal trend (slight increase in spring)
    seasonal = 0.02 * np.sin(np.linspace(0, np.pi, n_points))
    values += seasonal
    
    if damage_occurred:
        # Find damage point
        damage_idx = max(0, n_points - damage_date_offset // 5)
        
        # Apply damage
        damage_magnitude = -0.25 - np.random.random() * 0.1
        values[damage_idx] += damage_magnitude
        
        # Apply recovery pattern
        post_damage = n_points - damage_idx
        if post_damage > 1:
            if recovery_type == "fast":
                # Quick recovery (suspicious)
                recovery = np.linspace(0, -damage_magnitude * 0.9, post_damage)
            elif recovery_type == "slow":
                # Very slow recovery
                recovery = np.linspace(0, -damage_magnitude * 0.2, post_damage)
            elif recovery_type == "none":
                # No recovery
                recovery = np.zeros(post_damage)
            else:  # normal
                # Normal recovery
                recovery = np.linspace(0, -damage_magnitude * 0.5, post_damage)
            
            values[damage_idx:] += recovery
    
    # Clip to valid NDVI range
    values = np.clip(values, 0, 1)
    
    return NDVITimeSeriesSchema(
        parcel_id=parcel_id,
        timestamps=timestamps,
        ndvi_values=values.tolist(),
        source="simulated",
        resolution_days=5
    )


def analyze_claim_ndvi(claim: Dict) -> Dict:
    """
    Main entry point for analyzing NDVI time series for a claim.
    
    Args:
        claim: Claim dictionary with parcel_id or coordinates
        
    Returns:
        Dictionary with temporal features and risk assessment
    """
    parcel_id = claim.get("id_agriculteur", claim.get("parcel_id", "unknown"))
    
    # In production: Fetch real Sentinel-2 data via API
    # For now: Use simulation based on claim context
    damage_occurred = claim.get("sinistre_triggered", 0) == 1
    
    # Simulate data
    timeseries = simulate_ndvi_timeseries(
        parcel_id=parcel_id,
        base_ndvi=claim.get("ndvi_mean", 0.5),
        damage_occurred=damage_occurred,
        recovery_type="normal"  # Would be determined by actual data
    )
    
    # Analyze
    analyzer = NDVITimeSeriesAnalyzer()
    features = analyzer.analyze(timeseries)
    
    return {
        "temporal_features": asdict(features),
        "temporal_risk_score": features.temporal_risk_score,
        "anomaly_flags": features.anomaly_flags,
        "explanation": features.explanation,
        "data_points": len(timeseries.ndvi_values),
        "analysis_period_days": 90
    }
