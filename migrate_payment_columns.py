import sqlite3

DB_PATH = "billiard.db"

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

queries = [
    "ALTER TABLE sessions ADD COLUMN payment_method TEXT DEFAULT 'unpaid'",
    "ALTER TABLE sessions ADD COLUMN payment_status TEXT DEFAULT 'unpaid'",
    "ALTER TABLE sessions ADD COLUMN paid_at DATETIME"
]

for q in queries:
    try:
        cur.execute(q)
        print("OK:", q)
    except Exception as e:
        print("SKIP:", e)

conn.commit()
conn.close()

print("Migration payment columns selesai ✅")
