#!/usr/bin/env python3
import sqlite3
import json
import os
import shutil
import argparse
from datetime import datetime

DBPATH = os.path.join(os.path.dirname(__file__), '..', 'billiard.db')
LOGPATH = os.path.join(os.path.dirname(__file__), 'fix_session_totals.log')

parser = argparse.ArgumentParser(description='Fix session total_amount based on table + fnb + legacy orders')
parser.add_argument('--apply', action='store_true', help='Actually apply changes (default is dry-run)')
parser.add_argument('--sessions', type=str, help='Comma-separated list of session IDs to limit (optional)')
args = parser.parse_args()

if not os.path.exists(DBPATH):
    print(f'ERROR: DB not found at {DBPATH}')
    raise SystemExit(1)

con = sqlite3.connect(DBPATH)
con.row_factory = sqlite3.Row
cur = con.cursor()

# gather candidate sessions (closed or open) with potential mismatch
sessions = cur.execute("SELECT * FROM sessions WHERE status IN ('closed','open') ORDER BY id DESC LIMIT 1000").fetchall()

if args.sessions:
    allowed = set(int(x) for x in args.sessions.split(',') if x.strip())
else:
    allowed = None

candidates = []
for s in sessions:
    sid = s['id']
    if allowed and sid not in allowed:
        continue
    table_cost = int(s['table_cost'] or 0)
    session_total = int(s['total_amount'] or 0)

    # compute fnb_total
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
            items = cur.execute('SELECT subtotal FROM fnb_order_items WHERE fnb_order_id=?', (fnb_row['id'],)).fetchall()
            fnb_total = sum(int(it['subtotal'] or 0) for it in items)

    legacy_row = cur.execute('SELECT coalesce(sum(total),0) as s FROM orders WHERE session_id=?', (sid,)).fetchone()
    legacy_total = int(legacy_row['s'] or 0)

    expected = table_cost + fnb_total + legacy_total
    if expected != session_total:
        candidates.append({
            'session_id': sid,
            'table_cost': table_cost,
            'fnb_total': fnb_total,
            'fnb_order_id': fnb_order_id,
            'legacy_total': legacy_total,
            'current_total_amount': session_total,
            'expected_total': expected,
            'status': s['status']
        })

if not candidates:
    print('No sessions need fixing.')
    con.close()
    raise SystemExit(0)

print(json.dumps({'count': len(candidates), 'candidates': candidates}, indent=2, ensure_ascii=False))

if not args.apply:
    print('\nDry-run complete. To apply fixes, re-run with --apply (recommended: make a DB backup first).')
    con.close()
    raise SystemExit(0)

# apply changes: make a backup first
bak_name = f"billiard.db.backup.{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}"
bak_path = os.path.join(os.path.dirname(__file__), '..', bak_name)
shutil.copy2(DBPATH, bak_path)
print(f'Backup created: {bak_path}')

log_lines = []
for c in candidates:
    sid = c['session_id']
    expected = c['expected_total']
    # update sessions.total_amount
    cur.execute('UPDATE sessions SET total_amount=? WHERE id=?', (expected, sid))
    log_lines.append(f"UPDATE sessions SET total_amount={expected} WHERE id={sid}")
    # mark fnb_order as paid if exists
    if c['fnb_order_id']:
        cur.execute('UPDATE fnb_orders SET status="paid" WHERE id=?', (c['fnb_order_id'],))
        log_lines.append(f"UPDATE fnb_orders SET status=paid WHERE id={c['fnb_order_id']}")
    # mark legacy orders as paid
    # select order ids
    order_ids = [r[0] for r in cur.execute('SELECT id FROM orders WHERE session_id=?', (sid,)).fetchall()]
    for oid in order_ids:
        cur.execute('UPDATE orders SET status="paid" WHERE id=?', (oid,))
        log_lines.append(f"UPDATE orders SET status=paid WHERE id={oid}")

con.commit()
con.close()

with open(LOGPATH, 'a', encoding='utf-8') as f:
    f.write(f"\n# Fix run at {datetime.utcnow().isoformat()}\n")
    for l in log_lines:
        f.write(l + "\n")

print('Applied fixes. See log:', LOGPATH)
print('Done.')
