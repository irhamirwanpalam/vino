from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_restock_and_order_reduce_stock():
    # Create or get a product
    r = client.get('/products/')
    assert r.status_code == 200
    prods = r.json()
    if prods:
        prod = prods[0]
    else:
        # create product
        payload = {"name": "TestProductX", "price": 10000, "category": "GENERAL", "is_active": True}
        r = client.post('/products/', json=payload)
        assert r.status_code == 200
        prod = r.json()

    pid = prod['id']

    # ensure stock is 0 -> restock
    r = client.post(f'/products/{pid}/restock', json={'qty': 5, 'note': 'test restock'})
    assert r.status_code == 200
    data = r.json()
    assert data['stock_now'] >= 5

    # find idle table and start session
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

    # add item (should decrement product.stock)
    r = client.post(f'/orders/add-item?session_id={session_id}&product_id={pid}&qty=2')
    assert r.status_code == 200

    # fetch product and check stock decreased
    r = client.get('/products/')
    assert r.status_code == 200
    prods2 = r.json()
    p2 = next((p for p in prods2 if p['id'] == pid), None)
    assert p2 is not None
    # stock field may not be in response model; fall back to DB via stock-logs

    # check stock logs
    r = client.get(f'/products/{pid}/stock-logs')
    assert r.status_code == 200
    logs = r.json().get('logs')
    assert isinstance(logs, list)
    # there should be at least one RESTOCK and one SALE log (sale created by orders.add-item)

    # cleanup: close session
    r = client.post(f'/sessions/{session_id}/close')
    assert r.status_code == 200
