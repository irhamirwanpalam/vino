from fastapi.testclient import TestClient
import time
from main import app

client = TestClient(app)

print('Fetching /tables/status...')
res = client.get('/tables/status')
print('Status code:', res.status_code)
status = res.json()

idle = None
for t in status:
    if not t.get('is_running'):
        idle = t
        break

if not idle:
    print('No idle tables available to start. Exiting.')
    raise SystemExit(0)

table_number = idle['table_number']
print('Starting session on table', table_number)
res2 = client.post('/sessions/start', json={'table_number': table_number})
print('Start status:', res2.status_code, res2.text)
if res2.status_code != 200:
    raise SystemExit('Failed to start session')

sess = res2.json()
session_id = sess['id']
print('Started session id', session_id)

# create or get FNB order
print('Creating/getting FNB order for billing', session_id)
# ensure we have a token (seed owner + login)
print('Seeding owner user and obtaining token...')
client.post('/auth/seed-owner', json={'username':'owner','password':'owner123'})
res_login = client.post('/auth/login', json={'username':'owner','password':'owner123'})
if res_login.status_code != 200:
    print('Login failed:', res_login.status_code, res_login.text)
    raise SystemExit('Auth failed')
token = res_login.json().get('access_token')
headers = {'Authorization': f'Bearer {token}'}

res3 = client.post('/fnb/orders', json={'billing_id': session_id}, headers=headers)
print('Order status:', res3.status_code, res3.text)
if res3.status_code != 200:
    raise SystemExit('Failed to get/create fnb order')
order = res3.json()
order_id = order['id']
print('Order id', order_id)

# pick a menu item
print('Fetching menu items...')
res4 = client.get('/fnb/items', headers=headers)
items = res4.json()
if not items:
    raise SystemExit('No fnb items present')
item = items[0]
print('Adding item', item['id'], item.get('nama') or item.get('name'))
res5 = client.post(f'/fnb/orders/{order_id}/items', json={'fnb_item_id': item['id'], 'qty': 2}, headers=headers)
print('Add item status:', res5.status_code, res5.text)
if res5.status_code != 200:
    raise SystemExit('Failed to add item')

# close session
print('Closing session', session_id)
res6 = client.post(f'/sessions/{session_id}/close')
print('Close status:', res6.status_code, res6.text)
if res6.status_code != 200:
    raise SystemExit('Close failed')
close_data = res6.json()
print('Close response JSON:', close_data)

# pay session
print('Paying session', session_id)
res7 = client.post(f'/payments/pay/{session_id}', json={'method': 'cash'}, headers=headers)
print('Pay status:', res7.status_code, res7.text)
if res7.status_code != 200:
    raise SystemExit('Pay failed')
print('Pay response:', res7.json())

# fetch invoice HTML
print('Fetching invoice HTML...')
res8 = client.get(f'/invoice/{session_id}')
print('Invoice status:', res8.status_code)
print(res8.text[:800])

print('E2E flow complete')
