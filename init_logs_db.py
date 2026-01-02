import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path("data/sonbla.db")

def init_logs_db():
    print(f"🔧 Initializing System Logs in {DB_PATH}...")
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Create system_logs table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS system_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            details TEXT,
            severity TEXT DEFAULT 'INFO'
        )
        """)
        
        # Check if empty, seed if so
        cursor.execute("SELECT count(*) FROM system_logs")
        if cursor.fetchone()[0] == 0:
            print("  - Seeding initial log entries...")
            now = datetime.now().isoformat()
            
            logs = [
                (now, "SYSTEM", "STARTUP", "System initialized", "INFO"),
                (now, "SYSTEM", "DB_CHECK", "Database schema verified", "INFO"),
                (now, "ADMIN", "LOGIN", "Admin user logged in", "INFO"),
                (now, "CRON", "WEATHER_SYNC", "Weather data synced from OpenWeatherMap", "SUCCESS"),
            ]
            
            cursor.executemany("""
                INSERT INTO system_logs (timestamp, actor, action, details, severity)
                VALUES (?, ?, ?, ?, ?)
            """, logs)
                
        conn.commit()
        conn.close()
        print("✅ System Logs table initialized successfully.")
        
    except Exception as e:
        print(f"❌ Error initializing logs DB: {e}")

if __name__ == "__main__":
    init_logs_db()
