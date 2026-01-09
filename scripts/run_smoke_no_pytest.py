from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def run():
    try:
        print('Start session...')
        r = client.post('/sessions/start', json={'table_number': 1})
        print('status', r.status_code)
        s = r.json()
        session_id = s['id']
        print('session_id', session_id)

        print('Get products...')
        r = client.get('/products/')
        products = r.json()
        print('products_count', len(products))
        prod = products[0]

        print('Add item...')
        r = client.post(f"/orders/add-item?session_id={session_id}&product_id={prod['id']}&qty=1")
        print('add status', r.status_code, r.json())

        print('Close session...')
        r = client.post(f"/sessions/{session_id}/close")
        print('close status', r.status_code, r.json())

        print('Attempt pay (no auth token)...')
        r = client.post(f"/payments/pay/{session_id}", json={'method': 'cash'})
        print('pay status', r.status_code, r.json())

        print('Fetch invoice...')
        r = client.get(f"/invoice/{session_id}")
        print('invoice status', r.status_code, 'len', len(r.text))

        print('\nSMOKE RUN: SUCCESS')
    except Exception as e:
        print('SMOKE RUN: FAILED', type(e).__name__, e)

if __name__ == '__main__':
    run()
