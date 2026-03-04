import sqlite3
import json

db_path = "chroma_db/chroma.sqlite3"
try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # ChromaDB stores metadata in embedding_metadata table
    cursor.execute("SELECT string_value FROM embedding_metadata WHERE key = 'source' GROUP BY string_value;")
    rows = cursor.fetchall()
    
    print("Files currently embedded in the database:")
    if not rows:
        print("No sources found.")
    for row in rows:
        print(f"- {row[0]}")
        
    conn.close()
except Exception as e:
    print(f"Error reading SQLite db: {e}")
