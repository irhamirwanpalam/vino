import json
from fastapi.testclient import TestClient
from main import app


client = TestClient(app)


def find_idle_table():
    res = client.get('/tables/status')
    assert res.status_code == 200
    status = res.json()
    for t in status:
        if not t.get('is_running'):
            return t['table_number']
    raise SystemExit('No idle table available for test')


def create_open_session():
    table_number = find_idle_table()
    r = client.post('/sessions/start', json={'table_number': table_number})
    assert r.status_code == 200
    return r.json()['id']


def test_invoice_only_table():
    sid = create_open_session()
    # stop and close to compute totals
    client.post(f'/sessions/stop/{sid}')
    client.post(f'/sessions/{sid}/close')
    r = client.get(f'/invoice/{sid}')
    assert r.status_code == 200
    html = r.text
    assert 'Meja' in html


def test_invoice_with_fnb_menu():
    sid = create_open_session()
    # create fnb order
    # seed owner and authenticate (fnb endpoints require roles)
    client.post('/auth/seed-owner', json={'username': 'owner', 'password': 'owner123'})
    res_login = client.post('/auth/login', json={'username': 'owner', 'password': 'owner123'})
    assert res_login.status_code == 200
    token = res_login.json().get('access_token')
    headers = {'Authorization': f'Bearer {token}'}

    r = client.post('/fnb/orders', json={'billing_id': sid}, headers=headers)
    assert r.status_code == 200
    order = r.json()
    oid = order['id']
    # add an item (seed has items)
    res = client.post(f'/fnb/orders/{oid}/items', json={'fnb_item_id': 1, 'qty': 2}, headers=headers)
    assert res.status_code == 200
    client.post(f'/sessions/stop/{sid}')
    client.post(f'/sessions/{sid}/close')
    r = client.get(f'/invoice/{sid}')
    assert r.status_code == 200
    assert 'F&B (Menu)' in r.text


def test_invoice_with_legacy_orders():
    sid = create_open_session()
    # add legacy product via orders.add-item
    # assume product id 1 exists from seed
    r = client.post(f'/orders/add-item?session_id={sid}&product_id=1&qty=3')
    assert r.status_code == 200
    client.post(f'/sessions/stop/{sid}')
    client.post(f'/sessions/{sid}/close')
    r = client.get(f'/invoice/{sid}')
    assert r.status_code == 200
    assert 'F&B (Orders)' in r.text or 'F&B (Menu)' in r.text
