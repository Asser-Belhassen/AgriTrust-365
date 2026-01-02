"""
PHASE 5.2: Monitoring & Metrics
===============================
Tracks system performance, intent distribution, and risk scores.
No PII is stored.
"""

import sqlite3
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

# Database path
METRICS_DB_PATH = Path(__file__).parent.parent / "web" / "data" / "metrics.db"

def init_metrics_db():
    """Initialize the metrics database."""
    os.makedirs(METRICS_DB_PATH.parent, exist_ok=True)
    
    with sqlite3.connect(METRICS_DB_PATH) as conn:
        # Decisions / Events log
        conn.execute("""
            CREATE TABLE IF NOT EXISTS event_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                event_type TEXT NOT NULL,
                model_version TEXT,
                confidence_score REAL,
                details_json TEXT
            )
        """)
        
        
        # Audit Log (Immutable)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                trigger_type TEXT NOT NULL,
                entity_id TEXT,
                inputs_hash TEXT,
                model_version TEXT,
                decision_metadata TEXT
            )
        """)
        
        # Daily aggregated metrics (for fast dashboarding)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS daily_metrics (
                date TEXT PRIMARY KEY,
                total_requests INTEGER DEFAULT 0,
                intents_json TEXT, -- JSON map of intent counts
                avg_confidence REAL DEFAULT 0,
                fraud_flags INTEGER DEFAULT 0,
                sms_sent INTEGER DEFAULT 0,
                offline_syncs INTEGER DEFAULT 0
            )
        """)

@dataclass
class MetricEvent:
    event_type: str
    details: Dict[str, Any]
    confidence: float = 0.0
    model_version: str = "v1.0"

class MonitoringSystem:
    """Central monitoring system."""
    
    def __init__(self):
        init_metrics_db()
    
    def log_event(self, event: MetricEvent):
        """Log a single event."""
        try:
            with sqlite3.connect(METRICS_DB_PATH) as conn:
                conn.execute("""
                    INSERT INTO event_log 
                    (timestamp, event_type, model_version, confidence_score, details_json)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    datetime.now().isoformat(),
                    event.event_type,
                    event.model_version,
                    event.confidence,
                    json.dumps(event.details)
                ))
        except Exception as e:
            print(f"Error logging metric: {e}")

    def log_audit(self, audit_entry):
        """Log an immutable audit entry."""
        try:
            with sqlite3.connect(METRICS_DB_PATH) as conn:
                conn.execute("""
                    INSERT INTO audit_log 
                    (id, timestamp, trigger_type, entity_id, inputs_hash, model_version, decision_metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    audit_entry.id,
                    audit_entry.timestamp,
                    audit_entry.trigger_type,
                    audit_entry.entity_id,
                    audit_entry.inputs_hash,
                    audit_entry.model_version,
                    audit_entry.decision_metadata
                ))
        except Exception as e:
            print(f"Error logging audit: {e}")

    def log_decision(self, intent: str, confidence: float, is_fraud: bool = False):
        """Helper for decision logging."""
        self.log_event(MetricEvent(
            event_type="consultation_decision",
            confidence=confidence,
            details={
                "intent": intent,
                "is_fraud_flaged": is_fraud,
                "timestamp": datetime.now().isoformat()
            }
        ))

    def log_sms(self, success: bool, provider: str):
        """Helper for SMS logging."""
        self.log_event(MetricEvent(
            event_type="sms_delivery",
            details={
                "success": success,
                "provider": provider
            }
        ))

    def get_dashboard_stats(self, days: int = 7) -> Dict[str, Any]:
        """Get stats for dashboard."""
        stats = {
            "total_events": 0,
            "intents": {},
            "fraud_rate": 0.0,
            "recent_events": []
        }
        
        try:
            with sqlite3.connect(METRICS_DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                
                # Get recent raw events
                rows = conn.execute("""
                    SELECT * FROM event_log 
                    ORDER BY id DESC LIMIT 50
                """).fetchall()
                
                stats["recent_events"] = [dict(row) for row in rows]
                
                # Intent distribution
                cursor = conn.execute("""
                    SELECT json_extract(details_json, '$.intent') as intent, count(*) as count
                    FROM event_log
                    WHERE event_type = 'consultation_decision'
                    GROUP BY intent
                """)
                for row in cursor:
                    if row[0]:
                        stats["intents"][row[0]] = row[1]
                        
        except Exception as e:
            print(f"Error fetching stats: {e}")
            
        return stats

# Global instance
monitor = MonitoringSystem()
