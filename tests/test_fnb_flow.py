import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_fnb_order_flow():
    # ensure there is an idle table and start session
    res_status = client.get('/tables/status')
    assert res_status.status_code == 200
    idle = None
    for t in res_status.json():
        if not t.get('is_running'):
            idle = t
            break
    assert idle is not None

    r = client.post('/sessions/start', json={'table_number': idle['table_number']})
    assert r.status_code == 200
    s = r.json()
    session_id = s['id']

    # seed owner and create token for cashier actions (same pattern as smoke test)
    client.post('/auth/seed-owner', json={'username': 'owner', 'password': 'owner123'})
    res_login = client.post('/auth/login', json={'username': 'owner', 'password': 'owner123'})
    headers = {}
    if res_login.status_code == 200:
        headers['Authorization'] = f"Bearer {res_login.json().get('access_token')}"

    # create/open fnb order
    r = client.post('/fnb/orders', json={'billing_id': session_id}, headers=headers)
    assert r.status_code == 200
    order = r.json()
    order_id = order['id']

    # get items (requires auth)
    r = client.get('/fnb/items', headers=headers)
    assert r.status_code == 200
    items = r.json()
    assert len(items) > 0
    item = items[0]

    # record stock
    initial_stock = item['stok'] if 'stok' in item else item.get('stok', 0)

    # add item to order
    r = client.post(f'/fnb/orders/{order_id}/items', json={'fnb_item_id': item['id'], 'qty': 1}, headers=headers)
    assert r.status_code == 200
    res = r.json()
    assert res['message'] == 'OK'

    # check stock decreased
    r = client.get('/fnb/items', headers=headers)
    new_items = r.json()
    new_item = next((it for it in new_items if it['id'] == item['id']), None)
    assert new_item is not None
    assert new_item['stok'] == initial_stock - 1

    # list order items
    r = client.get(f'/fnb/orders/{order_id}/items', headers=headers)
    assert r.status_code == 200
    order_items = r.json()
    assert len(order_items) > 0
    order_item_id = order_items[0]['id']

    # remove item from order
    r = client.delete(f'/fnb/orders/{order_id}/items/{order_item_id}', headers=headers)
    assert r.status_code == 200

    # check stock restored
    r = client.get('/fnb/items', headers=headers)
    restored_items = r.json()
    restored_item = next((it for it in restored_items if it['id'] == item['id']), None)
    assert restored_item is not None
    assert restored_item['stok'] == initial_stock

    # cleanup: close session
    client.post(f'/sessions/{session_id}/close')
