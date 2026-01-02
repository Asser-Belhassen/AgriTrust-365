import sqlite3
from pathlib import Path

DB_PATH = Path('c:/Users/USER/Desktop/SonblaAI-master/data/sonbla.db')
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

try:
    # Try the exact query that failed
    claim_id = "FARM_000006"
    status = "Traité"
    decision = "Paiement automatique"
    justification = "Test"
    
    print("Executing UPDATE...")
    cursor.execute(
        "UPDATE claims SET statut = ?, decision_finale = ?, justification = ? WHERE id_agriculteur = ?", 
        (status, decision, justification, claim_id)
    )
    conn.commit()
    print("Update successful!")
except Exception as e:
    print(f"Error: {e}")
finally:
    conn.close()
