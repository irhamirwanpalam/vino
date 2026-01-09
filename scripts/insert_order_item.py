import sqlite3
conn=sqlite3.connect('billiard.db')
cur=conn.cursor()
cur.execute("INSERT INTO order_items (order_id, product_id, qty, price, subtotal) VALUES (?,?,?,?,?)", (1,1,2,5000,10000))
conn.commit()
print('Inserted order_item id', cur.lastrowid)
conn.close()
