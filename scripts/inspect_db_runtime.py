import os, sqlite3
print('CWD:', os.getcwd())
p='billiard.db'
print('DB exists:', os.path.exists(p))
if os.path.exists(p):
    conn=sqlite3.connect(p)
    cur=conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
    print('tables:', cur.fetchall())
    conn.close()
else:
    print('No DB file found')
