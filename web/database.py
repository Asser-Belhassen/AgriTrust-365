import sqlite3
import pandas as pd
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "sonbla.db"

def init_db():
    """Initialize SQLite database from CSV if it doesn't exist"""
    conn = sqlite3.connect(DB_PATH)
    
    if not DB_PATH.exists() or pd.read_sql_query("SELECT name FROM sqlite_master WHERE type='table' AND name='claims'", conn).empty:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        
        # Load claims
        farmers_csv = Path(__file__).parent.parent / "data" / "farmers.csv"
        if farmers_csv.exists():
            df = pd.read_csv(farmers_csv)
            df = df[df["sinistre_triggered"] == 1].copy()
            df["statut"] = "En attente"
            
            # Ensure decision columns exist
            if "decision_finale" not in df.columns: df["decision_finale"] = None
            if "justification" not in df.columns: df["justification"] = None
            
            df.to_sql("claims", conn, index=False, if_exists="replace")
            print(f"✅ Database initialized from CSV with decision columns.")
    else:
        # Migration: Add columns if they are missing in existing DB
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(claims)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if "decision_finale" not in columns:
            cursor.execute("ALTER TABLE claims ADD COLUMN decision_finale TEXT")
            print("🚀 Migrated: Added decision_finale column")
        if "justification" not in columns:
            cursor.execute("ALTER TABLE claims ADD COLUMN justification TEXT")
            print("🚀 Migrated: Added justification column")
        conn.commit()

    conn.close()

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_all_claims():
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT * FROM claims", conn)
    conn.close()
    return df

def get_farmer_claims(farmer_id):
    conn = get_db_connection()
    # Using pandas for simplicity but real SQL is better
    df = pd.read_sql_query("SELECT * FROM claims WHERE id_agriculteur = ?", conn, params=(farmer_id,))
    conn.close()
    return df

def save_claim(claim_dict):
    conn = get_db_connection()
    df = pd.DataFrame([claim_dict])
    df.to_sql("claims", conn, if_exists="append", index=False)
    conn.close()

def update_claim_status(claim_id, status, decision=None, justification=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if decision:
            cursor.execute(
                "UPDATE claims SET statut = ?, decision_finale = ?, justification = ? WHERE id_agriculteur = ?", 
                (status, decision, justification, claim_id)
            )
        else:
            cursor.execute("UPDATE claims SET statut = ? WHERE id_agriculteur = ?", (status, claim_id))
        conn.commit()
    except sqlite3.OperationalError as e:
        if "no such column" in str(e):
            print(f"⚠️ Column missing, attempting auto-repair: {e}")
            # Auto-repair: add missing columns
            try:
                cursor.execute("ALTER TABLE claims ADD COLUMN decision_finale TEXT")
            except: pass
            try:
                cursor.execute("ALTER TABLE claims ADD COLUMN justification TEXT")
            except: pass
            conn.commit()
            # Retry original operation
            if decision:
                cursor.execute(
                    "UPDATE claims SET statut = ?, decision_finale = ?, justification = ? WHERE id_agriculteur = ?", 
                    (status, decision, justification, claim_id)
                )
            else:
                cursor.execute("UPDATE claims SET statut = ? WHERE id_agriculteur = ?", (status, claim_id))
            conn.commit()
        else:
            raise e
    finally:
        conn.close()
