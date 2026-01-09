#!/usr/bin/env python3
import sqlite3
import json
import argparse
import os

DBPATH = os.path.join(os.path.dirname(__file__), '..', 'billiard.db')

parser = argparse.ArgumentParser(description='Inspect sessions and related F&B/orders')
parser.add_argument('--limit', type=int, default=5, help='how many recent sessions to show')
parser.add_argument('--session', type=int, help='specific session id to inspect')
args = parser.parse_args()

if not os.path.exists(DBPATH):
    print(f'ERROR: DB not found at {DBPATH}')
    raise SystemExit(1)

con = sqlite3.connect(DBPATH)
con.row_factory = sqlite3.Row
cur = con.cursor()

if args.session:
    sessions = cur.execute('SELECT * FROM sessions WHERE id=?', (args.session,)).fetchall()
else:
    sessions = cur.execute('SELECT * FROM sessions ORDER BY id DESC LIMIT ?', (args.limit,)).fetchall()

out = []
for s in sessions:
    sid = s['id']
    sess = dict(s)
    # fnb_orders
    fnb_orders = cur.execute('SELECT * FROM fnb_orders WHERE billing_id=? ORDER BY id DESC', (sid,)).fetchall()
    fnb_list = []
    for fo in fnb_orders:
        fo_d = dict(fo)
        items = cur.execute('SELECT * FROM fnb_order_items WHERE fnb_order_id=? ORDER BY id', (fo['id'],)).fetchall()
        fo_d['items'] = [dict(it) for it in items]
        # attach menu names if available
        for it in fo_d['items']:
            fi = cur.execute('SELECT * FROM fnb_items WHERE id=?', (it['fnb_item_id'],)).fetchone()
            it['nama'] = fi['nama'] if fi else None
        fnb_list.append(fo_d)

    # legacy orders
    legacy_orders = cur.execute('SELECT * FROM orders WHERE session_id=? ORDER BY id DESC', (sid,)).fetchall()
    legacy_list = []
    for lo in legacy_orders:
        lo_d = dict(lo)
        items = cur.execute('SELECT * FROM order_items WHERE order_id=? ORDER BY id', (lo['id'],)).fetchall()
        lo_d['items'] = [dict(it) for it in items]
        for it in lo_d['items']:
            p = cur.execute('SELECT * FROM products WHERE id=?', (it['product_id'],)).fetchone()
            it['product_name'] = p['name'] if p else None
        legacy_list.append(lo_d)

    out.append({'session': sess, 'fnb_orders': fnb_list, 'legacy_orders': legacy_list})

print(json.dumps(out, indent=2, ensure_ascii=False))
con.close()
