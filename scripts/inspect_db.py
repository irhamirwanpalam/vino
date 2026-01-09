import sqlite3
import json

DB='billiard.db'
conn=sqlite3.connect(DB)
cur=conn.cursor()
print('TABLES:')
for row in cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"): print(row[0])
print('\nORDERS:')
for row in cur.execute('SELECT id, session_id, total, status FROM orders'): print(row)
print('\nORDER_ITEMS:')
for row in cur.execute('SELECT id, order_id, product_id, qty, price, subtotal FROM order_items'): print(row)
print('\nPRODUCTS:')
for row in cur.execute('SELECT id, name, price, is_active FROM products'): print(row)
conn.close()
