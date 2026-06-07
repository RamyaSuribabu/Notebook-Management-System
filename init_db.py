import sqlite3
conn=sqlite3.connect("notesdb.db")
with open('schema.sql','r') as f:
    conn.executescript(f.read())
conn.commit()
conn.close()
print("database initialized successfully")
