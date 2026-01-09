#!/usr/bin/env python3
import sqlite3
import json
import os

DBPATH = os.path.join(os.path.dirname(__file__), '..', 'billiard.db')

if not os.path.exists(DBPATH):
    print('ERROR: billiard.db not found')
    raise SystemExit(1)

con = sqlite3.connect(DBPATH)
con.row_factory = sqlite3.Row
cur = con.cursor()

# select closed sessions (recent)
sessions = cur.execute("SELECT * FROM sessions WHERE status IN ('closed','open') ORDER BY id DESC LIMIT 200").fetchall()

issues = []
for s in sessions:
    sid = s['id']
    table_cost = int(s['table_cost'] or 0)
    session_total = int(s['total_amount'] or 0)

    # compute fnb_total: find latest fnb_orders for billing_id
    fnb_row = cur.execute('SELECT * FROM fnb_orders WHERE billing_id=? ORDER BY id DESC LIMIT 1', (sid,)).fetchone()
    fnb_total = 0
    fnb_order_id = None
    if fnb_row:
        fnb_order_id = fnb_row['id']
        if fnb_row['total'] is not None:
            fnb_total = int(fnb_row['total'] or 0)
        elif fnb_row['total_amount'] is not None:
            fnb_total = int(fnb_row['total_amount'] or 0)
        else:
            # sum items
            items = cur.execute('SELECT subtotal FROM fnb_order_items WHERE fnb_order_id=?', (fnb_row['id'],)).fetchall()
            fnb_total = sum(int(it['subtotal'] or 0) for it in items)

    # legacy orders sum
    legacy_total_row = cur.execute('SELECT coalesce(sum(total),0) as s FROM orders WHERE session_id=?', (sid,)).fetchone()
    legacy_total = int(legacy_total_row['s'] or 0)

    expected = table_cost + fnb_total + legacy_total

    if expected != session_total:
        issues.append({
            'session_id': sid,
            'table_cost': table_cost,
            'fnb_total': fnb_total,
            'fnb_order_id': fnb_order_id,
            'legacy_total': legacy_total,
            'current_total_amount': session_total,
            'expected_total': expected,
            'status': s['status'],
            'start_time': s['start_time'],
            'end_time': s['end_time']
        })

print(json.dumps({'count_issues': len(issues), 'issues': issues}, indent=2, ensure_ascii=False))
con.close()
