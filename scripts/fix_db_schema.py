import sqlite3

DB='billiard.db'
conn=sqlite3.connect(DB)
cur=conn.cursor()

def ensure_column(table, col_def):
    # col_def like 'total INTEGER DEFAULT 0'
    col_name = col_def.split()[0]
    cur.execute(f"PRAGMA table_info({table})")
    cols = [r[1] for r in cur.fetchall()]
    if col_name not in cols:
        print(f"Adding column {col_name} to {table}")
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {col_def}")
        conn.commit()
    else:
        print(f"Column {col_name} already exists in {table}")

# Ensure orders table has expected columns
ensure_column('orders', 'total INTEGER DEFAULT 0')
ensure_column('orders', "status TEXT DEFAULT 'open'")
ensure_column('orders', 'created_at DATETIME')

# Ensure order_items has subtotal
ensure_column('order_items', 'subtotal INTEGER DEFAULT 0')

# Ensure products has stock column for inventory
ensure_column('products', 'stock INTEGER DEFAULT 0')

conn.close()
print('Done')
