import sqlite3
from pathlib import Path

DB_PATH = Path('c:/Users/USER/Desktop/SonblaAI-master/data/sonbla.db')
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

def add_col(col):
    try:
        cursor.execute(f"ALTER TABLE claims ADD COLUMN {col} TEXT")
        print(f"✅ Added {col}")
    except sqlite3.OperationalError:
        print(f"ℹ️ {col} already exists")

add_col("decision_finale")
add_col("justification")

conn.commit()
conn.close()
print("Migration completed.")
