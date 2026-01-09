import sqlite3
c=sqlite3.connect('billiard.db').cursor()
print('order_items schema:')
for r in c.execute("PRAGMA table_info(order_items)"):
    print(r)
print('\norders schema:')
for r in c.execute("PRAGMA table_info(orders)"):
    print(r)
