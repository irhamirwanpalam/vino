import sqlite3
conn=sqlite3.connect('billiard.db')
cur=conn.cursor()
print('products schema:')
for r in cur.execute("PRAGMA table_info(products)"):
    print(r)
conn.close()
