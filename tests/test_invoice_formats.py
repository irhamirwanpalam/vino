from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_invoice_default_receipt():
    # find idle table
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
    sid = s['id']

    # default invoice (receipt)
    r = client.get(f'/invoice/{sid}')
    assert r.status_code == 200
    assert '<html' in r.text.lower()
    assert 'GRAND TOTAL' in r.text.upper()


def test_invoice_a4_format():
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
    sid = s['id']

    r = client.get(f'/invoice/{sid}?format=a4')
    assert r.status_code == 200
    assert '<html' in r.text.lower()
    assert 'GRAND TOTAL' in r.text.upper()
