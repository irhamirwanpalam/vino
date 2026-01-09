import sqlite3
conn=sqlite3.connect('billiard.db')
cur=conn.cursor()
print('order_items schema:')
for r in cur.execute("PRAGMA table_info(order_items)"):
    print(r)
print('\norders schema:')
for r in cur.execute("PRAGMA table_info(orders)"):
    print(r)
conn.close()
