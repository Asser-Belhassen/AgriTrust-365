import sqlite3
from pathlib import Path
import pandas as pd

DB_PATH = Path('c:/Users/USER/Desktop/SonblaAI-master/data/sonbla.db')
print(f"Checking database at: {DB_PATH}")

if not DB_PATH.exists():
    print("Database file does not exist!")
else:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    print(f"Tables: {tables}")
    
    for table in tables:
        table_name = table[0]
        print(f"\nColumns in {table_name}:")
        cursor.execute(f"PRAGMA table_info({table_name})")
        for col in cursor.fetchall():
            print(col)
            
    conn.close()
