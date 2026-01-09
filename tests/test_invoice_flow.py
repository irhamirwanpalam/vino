from fastapi.testclient import TestClient
from main import app


def test_close_pay_invoice_flow():
    client = TestClient(app)

    # find idle table
    res = client.get('/tables/status')
    assert res.status_code == 200
    status = res.json()
    idle = None
    for t in status:
        if not t.get('is_running'):
            idle = t
            break
    assert idle is not None

    # start session
    start = client.post('/sessions/start', json={'table_number': idle['table_number']})
    assert start.status_code == 200
    sess = start.json()
    session_id = sess['id']

    # seed owner and login
    client.post('/auth/seed-owner', json={'username': 'owner', 'password': 'owner123'})
    login = client.post('/auth/login', json={'username': 'owner', 'password': 'owner123'})
    assert login.status_code == 200
    token = login.json().get('access_token')
    headers = {'Authorization': f'Bearer {token}'}

    # create/get fnb order
    res_order = client.post('/fnb/orders', json={'billing_id': session_id}, headers=headers)
    assert res_order.status_code == 200
    order = res_order.json()
    order_id = order['id']

    # get items and add first item
    res_items = client.get('/fnb/items', headers=headers)
    assert res_items.status_code == 200
    items = res_items.json()
    assert items
    item = items[0]
    add = client.post(f'/fnb/orders/{order_id}/items', json={'fnb_item_id': item['id'], 'qty': 1}, headers=headers)
    assert add.status_code == 200

    # close
    res_close = client.post(f'/sessions/{session_id}/close')
    assert res_close.status_code == 200
    close_json = res_close.json()
    assert 'grand_total' in close_json
    # ensure session is closed
    r_sess = client.get(f'/sessions/open')
    # session should not be in open list
    open_sessions = r_sess.json()
    assert all(s.get('id') != session_id for s in open_sessions)

    # pay
    res_pay = client.post(f'/payments/pay/{session_id}', json={'method': 'cash'}, headers=headers)
    assert res_pay.status_code == 200
    pay_json = res_pay.json()
    assert pay_json.get('total_amount') == close_json.get('grand_total')
    # verify payment status on session
    r_get = client.get(f'/sessions/open')
    assert r_get.status_code == 200
    assert all(s.get('id') != session_id for s in r_get.json())

    # invoice
    res_inv = client.get(f'/invoice/{session_id}')
    assert res_inv.status_code == 200
    assert str(close_json.get('grand_total')) in res_inv.text or 'GRAND TOTAL' in res_inv.text
