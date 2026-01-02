import sqlite3
from datetime import datetime
from pathlib import Path

class SystemLogger:
    def __init__(self, db_path="data/sonbla.db"):
        self.db_path = db_path

    def log(self, actor: str, action: str, details: str, severity: str = "INFO"):
        """
        Log a system event.
        Severity: INFO, SUCCESS, WARNING, ERROR, CRITICAL
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT INTO system_logs (timestamp, actor, action, details, severity)
                    VALUES (?, ?, ?, ?, ?)
                """, (datetime.now().isoformat(), actor, action, details, severity))
        except Exception as e:
            print(f"Error logging event: {e}")

    def get_recent_logs(self, limit=20):
        """Fetch recent logs for the feed."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute("""
                    SELECT * FROM system_logs 
                    ORDER BY timestamp DESC 
                    LIMIT ?
                """, (limit,)).fetchall()
                return [dict(row) for row in rows]
        except Exception as e:
            print(f"Error fetching logs: {e}")
            return []

# Singleton instance
logger = SystemLogger()
