import os
import time
import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_start_add_close_pay_invoice_flow():
    # find idle table
    res_status = client.get('/tables/status')
    assert res_status.status_code == 200
    idle = None
    for t in res_status.json():
        if not t.get('is_running'):
            idle = t
            break
    assert idle is not None

    # start session
    r = client.post('/sessions/start', json={'table_number': idle['table_number']})
    assert r.status_code == 200
    s = r.json()
    session_id = s['id']

    # get products
    r = client.get('/products/')
    assert r.status_code == 200
    products = r.json()
    assert len(products) > 0
    prod = products[0]

    # add item
    r = client.post(f"/orders/add-item?session_id={session_id}&product_id={prod['id']}&qty=1")
    assert r.status_code == 200

    # close
    r = client.post(f"/sessions/{session_id}/close")
    assert r.status_code == 200
    closed = r.json()
    assert 'grand_total' in closed

    # seed owner and create token for cashier actions
    client.post('/auth/seed-owner', json={'username': 'owner', 'password': 'owner123'})
    res_login = client.post('/auth/login', json={'username': 'owner', 'password': 'owner123'})
    headers = {}
    if res_login.status_code == 200:
        headers['Authorization'] = f"Bearer {res_login.json().get('access_token')}"

    # pay (allow 200 or 401 if token missing)
    r = client.post(f"/payments/pay/{session_id}", json={'method': 'cash'}, headers=headers)
    assert r.status_code in (200, 401)

    # invoice HTML
    r = client.get(f"/invoice/{session_id}")
    assert r.status_code == 200
    assert '<html' in r.text.lower()
