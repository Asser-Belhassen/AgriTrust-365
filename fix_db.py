import sqlite3
from pathlib import Path

# Path to the database
DB_PATH = Path("data/sonbla.db")

def fix_database():
    if not DB_PATH.exists():
        print(f"❌ Database not found at {DB_PATH}")
        return

    print(f"🔧 Fixing database at {DB_PATH}...")
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Check existing columns
        cursor.execute("PRAGMA table_info(claims)")
        columns = [col[1] for col in cursor.fetchall()]
        print(f"Current columns: {columns}")
        
        # Add missing columns
        if "decision_finale" not in columns:
            print("Adding 'decision_finale' column...")
            cursor.execute("ALTER TABLE claims ADD COLUMN decision_finale TEXT")
            
        if "justification" not in columns:
            print("Adding 'justification' column...")
            cursor.execute("ALTER TABLE claims ADD COLUMN justification TEXT")
            
        conn.commit()
        conn.close()
        print("✅ Database schema updated successfully.")
        
    except Exception as e:
        print(f"❌ Error fixing database: {e}")

if __name__ == "__main__":
    fix_database()
