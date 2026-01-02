import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path("data/sonbla.db")

def init_policy_db():
    print(f"🔧 Initializing Policy Versioning in {DB_PATH}...")
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Create policy_versions table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS policy_versions (
            version_id TEXT PRIMARY KEY,
            rule_name TEXT NOT NULL,
            rule_type TEXT NOT NULL,  -- 'threshold', 'multiplier', 'logic'
            value_json TEXT NOT NULL,
            valid_from TIMESTAMP NOT NULL,
            valid_to TIMESTAMP,
            author_id TEXT,
            change_reason TEXT,
            is_active BOOLEAN DEFAULT 1
        )
        """)
        
        # Insert initial default policies (v1.0) if empty
        cursor.execute("SELECT count(*) FROM policy_versions")
        if cursor.fetchone()[0] == 0:
            print("  - Seeding default policies (v1.0)...")
            now = datetime.now().isoformat()
            defaults = [
                ("v1.0_hail", "hail_sensitivity", "threshold", "0.7", now, "System"),
                ("v1.0_drought", "drought_days_limit", "threshold", "21", now, "System"),
                ("v1.0_flood", "flood_mm_limit", "threshold", "50", now, "System"),
                ("v1.0_risk_high", "risk_multiplier_high", "multiplier", "0.60", now, "System"),
            ]
            
            for vid, name, rtype, val, date, author in defaults:
                cursor.execute("""
                INSERT INTO policy_versions (version_id, rule_name, rule_type, value_json, valid_from, author_id, change_reason)
                VALUES (?, ?, ?, ?, ?, ?, 'Initial System Boot')
                """, (vid, name, rtype, val, date, author))
                
        conn.commit()
        conn.close()
        print("✅ Policy Versioning initialized successfully.")
        
    except Exception as e:
        print(f"❌ Error initializing policy DB: {e}")

if __name__ == "__main__":
    init_policy_db()
