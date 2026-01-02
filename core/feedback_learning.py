"""
PHASE 4.1: Expert Feedback Learning System (Human-in-the-Loop RL)
==================================================================
Implements offline batch learning from expert validation decisions.
Uses contextual bandit approach for policy updates.
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np

# Database path for feedback storage
FEEDBACK_DB_PATH = Path(__file__).parent.parent / "data" / "expert_feedback.db"


class ExpertFeedbackSchema:
    """
    Schema for expert feedback storage.
    Each record captures the full context of an expert validation.
    """
    FIELDS = {
        "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
        "claim_id": "TEXT NOT NULL",
        "timestamp": "TEXT NOT NULL",
        # AI decision context
        "ai_suspected_fraud": "INTEGER",  # 0 or 1
        "ai_risk_score": "REAL",
        "ai_recommended_action": "INTEGER",
        # Expert verdict
        "expert_verdict": "TEXT",  # 'fraud' or 'no_fraud'
        "expert_confidence": "REAL",  # 0-1
        # Contextual features for learning
        "region": "TEXT",
        "crop_type": "TEXT",
        "ndvi_pattern": "TEXT",  # JSON serialized
        "weather_context": "TEXT",  # JSON serialized
        "claim_amount": "REAL",
        "satellite_score": "REAL",
        # Computed reward
        "reward": "REAL",
        "reward_type": "TEXT",  # 'true_positive', 'false_positive', 'true_negative', 'false_negative'
    }


class FeedbackDatabase:
    """
    SQLite database wrapper for expert feedback storage.
    """
    
    def __init__(self, db_path: Path = FEEDBACK_DB_PATH):
        self.db_path = db_path
        self._ensure_db()
    
    def _ensure_db(self):
        """Initialize database and tables if not exists."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create expert_feedback table
        fields_sql = ", ".join([f"{k} {v}" for k, v in ExpertFeedbackSchema.FIELDS.items()])
        cursor.execute(f"CREATE TABLE IF NOT EXISTS expert_feedback ({fields_sql})")
        
        # Create policy_updates table for audit
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS policy_updates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                update_type TEXT,
                context_key TEXT,
                old_weight REAL,
                new_weight REAL,
                batch_size INTEGER,
                total_reward REAL,
                explanation TEXT
            )
        """)
        
        conn.commit()
        conn.close()
    
    def store_feedback(self, feedback: Dict) -> int:
        """Store a new expert feedback record."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        feedback["timestamp"] = datetime.now().isoformat()
        
        # Calculate reward based on AI prediction vs expert verdict
        reward, reward_type = self._compute_reward(feedback)
        feedback["reward"] = reward
        feedback["reward_type"] = reward_type
        
        # Serialize JSON fields
        if isinstance(feedback.get("ndvi_pattern"), dict):
            feedback["ndvi_pattern"] = json.dumps(feedback["ndvi_pattern"])
        if isinstance(feedback.get("weather_context"), dict):
            feedback["weather_context"] = json.dumps(feedback["weather_context"])
        
        columns = [k for k in ExpertFeedbackSchema.FIELDS.keys() if k != "id"]
        values = [feedback.get(k) for k in columns]
        placeholders = ", ".join(["?" for _ in columns])
        
        cursor.execute(
            f"INSERT INTO expert_feedback ({', '.join(columns)}) VALUES ({placeholders})",
            values
        )
        feedback_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return feedback_id
    
    def _compute_reward(self, feedback: Dict) -> Tuple[float, str]:
        """
        Compute reward signal based on AI prediction vs expert verdict.
        
        Returns:
            (reward_value, reward_type)
        """
        ai_suspected = feedback.get("ai_suspected_fraud", 0) == 1
        expert_says_fraud = feedback.get("expert_verdict") == "fraud"
        
        if ai_suspected and expert_says_fraud:
            # True Positive: AI correctly suspected fraud
            return 1.0, "true_positive"
        elif ai_suspected and not expert_says_fraud:
            # False Positive: AI wrongly suspected fraud (costly investigation)
            return -0.5, "false_positive"
        elif not ai_suspected and expert_says_fraud:
            # False Negative: AI missed fraud (very bad)
            return -1.0, "false_negative"
        else:
            # True Negative: AI correctly cleared claim
            return 0.2, "true_negative"
    
    def get_feedback_batch(self, limit: int = 100, region: str = None, crop: str = None) -> List[Dict]:
        """Retrieve feedback records for batch learning."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        query = "SELECT * FROM expert_feedback"
        params = []
        conditions = []
        
        if region:
            conditions.append("region = ?")
            params.append(region)
        if crop:
            conditions.append("crop_type = ?")
            params.append(crop)
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        query += f" ORDER BY timestamp DESC LIMIT {limit}"
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def log_policy_update(self, update_info: Dict):
        """Log a policy update for auditability."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO policy_updates 
            (timestamp, update_type, context_key, old_weight, new_weight, batch_size, total_reward, explanation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().isoformat(),
            update_info.get("update_type"),
            update_info.get("context_key"),
            update_info.get("old_weight"),
            update_info.get("new_weight"),
            update_info.get("batch_size"),
            update_info.get("total_reward"),
            update_info.get("explanation")
        ))
        
        conn.commit()
        conn.close()


class ContextualBanditLearner:
    """
    Contextual Bandit for adaptive risk scoring.
    
    Uses tabular Q-learning with context discretization.
    Context = (region, crop_type, risk_level)
    
    Learns to adjust risk biases based on expert feedback.
    """
    
    def __init__(self, learning_rate: float = 0.1, discount_factor: float = 0.95):
        self.alpha = learning_rate
        self.gamma = discount_factor
        
        # Risk adjustment weights per context
        # Key: (region, crop_type) -> weight adjustment
        self.risk_adjustments: Dict[Tuple[str, str], float] = {}
        
        # Default weight
        self.default_adjustment = 0.0
        
        # Load existing weights
        self._load_weights()
    
    def _weights_path(self) -> Path:
        return Path(__file__).parent.parent / "data" / "risk_weights.json"
    
    def _load_weights(self):
        """Load previously learned weights."""
        path = self._weights_path()
        if path.exists():
            try:
                with open(path, "r") as f:
                    data = json.load(f)
                    # Convert string keys back to tuples
                    self.risk_adjustments = {
                        tuple(k.split("|")): v 
                        for k, v in data.get("adjustments", {}).items()
                    }
                    self.default_adjustment = data.get("default", 0.0)
            except Exception as e:
                print(f"[FeedbackLearner] Could not load weights: {e}")
    
    def _save_weights(self):
        """Persist learned weights."""
        path = self._weights_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        
        # Convert tuple keys to strings for JSON
        data = {
            "adjustments": {
                f"{k[0]}|{k[1]}": v 
                for k, v in self.risk_adjustments.items()
            },
            "default": self.default_adjustment
        }
        
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
    
    def get_risk_adjustment(self, region: str, crop_type: str) -> float:
        """
        Get the learned risk adjustment for a context.
        
        Returns a value to ADD to the base risk score.
        Positive = increase risk, Negative = decrease risk.
        """
        key = (region, crop_type)
        return self.risk_adjustments.get(key, self.default_adjustment)
    
    def batch_update(self, feedback_records: List[Dict], db: FeedbackDatabase) -> Dict:
        """
        Perform batch policy update from expert feedback.
        
        Args:
            feedback_records: List of feedback dictionaries
            db: Database for logging updates
            
        Returns:
            Summary of updates performed
        """
        if not feedback_records:
            return {"status": "no_data", "updates": 0}
        
        # Group feedback by context
        context_rewards: Dict[Tuple[str, str], List[float]] = {}
        
        for record in feedback_records:
            region = record.get("region", "unknown")
            crop = record.get("crop_type", "unknown")
            reward = record.get("reward", 0)
            
            key = (region, crop)
            if key not in context_rewards:
                context_rewards[key] = []
            context_rewards[key].append(reward)
        
        updates_performed = []
        
        for context_key, rewards in context_rewards.items():
            if len(rewards) < 3:  # Need minimum samples for reliable update
                continue
            
            avg_reward = np.mean(rewards)
            old_weight = self.risk_adjustments.get(context_key, 0.0)
            
            # Update rule: If rewards are negative, increase risk scrutiny
            # If rewards are positive, system is well-calibrated
            if avg_reward < -0.2:
                # Too many false negatives/positives - adjust
                delta = -avg_reward * 0.1  # Scale adjustment
                new_weight = old_weight + delta
            elif avg_reward > 0.5:
                # System is overestimating risk - relax
                new_weight = old_weight - 0.05
            else:
                new_weight = old_weight  # Keep stable
            
            # Clip to reasonable range
            new_weight = max(-0.3, min(0.3, new_weight))
            
            self.risk_adjustments[context_key] = new_weight
            
            # Log update
            update_info = {
                "update_type": "batch_q_update",
                "context_key": f"{context_key[0]}|{context_key[1]}",
                "old_weight": old_weight,
                "new_weight": new_weight,
                "batch_size": len(rewards),
                "total_reward": sum(rewards),
                "explanation": f"Avg reward {avg_reward:.3f} led to adjustment from {old_weight:.3f} to {new_weight:.3f}"
            }
            db.log_policy_update(update_info)
            updates_performed.append(update_info)
        
        # Save updated weights
        self._save_weights()
        
        return {
            "status": "success",
            "updates": len(updates_performed),
            "details": updates_performed
        }
    
    def explain_adjustment(self, region: str, crop_type: str) -> str:
        """
        Provide human-readable explanation of risk adjustment.
        """
        adj = self.get_risk_adjustment(region, crop_type)
        
        if adj > 0.1:
            return f"Le système a appris à être plus vigilant pour {crop_type} dans {region} (ajustement +{adj:.1%})"
        elif adj < -0.1:
            return f"Le système a appris à être plus confiant pour {crop_type} dans {region} (ajustement {adj:.1%})"
        else:
            return f"Pas d'ajustement significatif appris pour {crop_type} dans {region}"


# Integration with existing RL Decision Engine
class AdaptiveClaimTriageRL:
    """
    Enhanced RL engine that incorporates learned adjustments from expert feedback.
    
    This wraps the existing ClaimTriageRL and applies learned risk adjustments.
    """
    
    def __init__(self, base_rl_engine, feedback_learner: ContextualBanditLearner):
        self.base_engine = base_rl_engine
        self.learner = feedback_learner
    
    def choose_action(self, claim: Dict) -> Dict:
        """
        Enhanced action selection with learned adjustments.
        """
        # Get context
        region = claim.get("region", claim.get("gouvernorat", "unknown"))
        crop = claim.get("culture", claim.get("crop_type", "unknown"))
        
        # Get learned adjustment
        adjustment = self.learner.get_risk_adjustment(region, crop)
        
        # Apply adjustment to fraud probability
        original_prob = claim.get("probability_sinistre", 0)
        adjusted_prob = max(0, min(1, original_prob + adjustment))
        
        # Create modified claim for base engine
        adjusted_claim = claim.copy()
        adjusted_claim["probability_sinistre"] = adjusted_prob
        
        # Get base decision
        result = self.base_engine.choose_action(adjusted_claim)
        
        # Add explanation about learned adjustment
        if abs(adjustment) > 0.01:
            explanation = self.learner.explain_adjustment(region, crop)
            result["learned_adjustment"] = adjustment
            result["learned_explanation"] = explanation
            result["reasoning"] = result.get("reasoning", "") + f" {explanation}"
        
        return result


# Convenience functions for route integration
def create_feedback_system():
    """Factory function to create the complete feedback system."""
    db = FeedbackDatabase()
    learner = ContextualBanditLearner()
    return db, learner


def store_expert_decision(
    claim_id: str,
    ai_suspected_fraud: bool,
    ai_risk_score: float,
    ai_action: int,
    expert_verdict: str,
    claim_context: Dict
) -> int:
    """
    Store an expert validation decision.
    
    Args:
        claim_id: Unique claim identifier
        ai_suspected_fraud: Whether AI flagged this as suspicious
        ai_risk_score: AI's risk score (0-1)
        ai_action: AI's recommended action (0-3)
        expert_verdict: Expert's final verdict ('fraud' or 'no_fraud')
        claim_context: Dict with region, crop_type, satellite_score, etc.
        
    Returns:
        Feedback record ID
    """
    db = FeedbackDatabase()
    
    feedback = {
        "claim_id": claim_id,
        "ai_suspected_fraud": 1 if ai_suspected_fraud else 0,
        "ai_risk_score": ai_risk_score,
        "ai_recommended_action": ai_action,
        "expert_verdict": expert_verdict,
        "expert_confidence": claim_context.get("expert_confidence", 0.9),
        "region": claim_context.get("region"),
        "crop_type": claim_context.get("crop_type"),
        "ndvi_pattern": claim_context.get("ndvi_pattern"),
        "weather_context": claim_context.get("weather_context"),
        "claim_amount": claim_context.get("claim_amount"),
        "satellite_score": claim_context.get("satellite_score"),
    }
    
    return db.store_feedback(feedback)


def run_batch_learning() -> Dict:
    """
    Run batch learning update from accumulated feedback.
    Should be called periodically (e.g., daily cron job).
    """
    db = FeedbackDatabase()
    learner = ContextualBanditLearner()
    
    # Get recent feedback
    feedback_records = db.get_feedback_batch(limit=200)
    
    # Perform batch update
    result = learner.batch_update(feedback_records, db)
    
    print(f"[FeedbackLearning] Batch update complete: {result}")
    return result
