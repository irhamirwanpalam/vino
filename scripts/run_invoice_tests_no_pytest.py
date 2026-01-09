from fastapi.testclient import TestClient
from main import app
import sys

client = TestClient(app)

def assert_true(cond, msg):
    if not cond:
        print('FAIL:', msg)
        return False
    print('OK :', msg)
    return True

def test_invoice_default_receipt():
    r = client.post('/sessions/start', json={'table_number': 2})
    if r.status_code != 200:
        print('Cannot create session:', r.status_code, r.text)
        return False
    s = r.json()
    sid = s['id']

    r = client.get(f'/invoice/{sid}')
    ok = True
    ok &= assert_true(r.status_code == 200, 'GET /invoice default -> 200')
    ok &= assert_true('<html' in r.text.lower(), 'Contains <html>')
    ok &= assert_true('GRAND TOTAL' in r.text.upper(), 'Contains GRAND TOTAL')
    return ok

def test_invoice_a4_format():
    r = client.post('/sessions/start', json={'table_number': 3})
    if r.status_code != 200:
        print('Cannot create session:', r.status_code, r.text)
        return False
    s = r.json()
    sid = s['id']

    r = client.get(f'/invoice/{sid}?format=a4')
    ok = True
    ok &= assert_true(r.status_code == 200, 'GET /invoice?format=a4 -> 200')
    ok &= assert_true('<html' in r.text.lower(), 'Contains <html>')
    ok &= assert_true('GRAND TOTAL' in r.text.upper(), 'Contains GRAND TOTAL')
    return ok

def main():
    print('Running invoice format tests (no pytest)')
    all_ok = True
    all_ok &= test_invoice_default_receipt()
    all_ok &= test_invoice_a4_format()
    if all_ok:
        print('\nALL TESTS PASSED')
        sys.exit(0)
    else:
        print('\nSOME TESTS FAILED')
        sys.exit(2)

if __name__ == '__main__':
    main()
