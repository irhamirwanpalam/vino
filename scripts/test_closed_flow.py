from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

print('Fetching /tables/status...')
res = client.get('/tables/status')
print('Status code:', res.status_code)
try:
    status = res.json()
except Exception as e:
    print('Failed parse JSON:', e)
    print(res.text)
    raise

running = None
for t in status:
    if t.get('is_running') and t.get('session') and t['session'].get('session_id'):
        running = t
        break

if not running:
    print('No running sessions found.')
    exit(0)

session_id = running['session']['session_id']
print('Found running session:', session_id)

print(f'POST /sessions/{session_id}/close')
res2 = client.post(f'/sessions/{session_id}/close')
print('Close status:', res2.status_code)
print(res2.json())

print('Fetching invoice HTML (first 400 chars)...')
res3 = client.get(f'/invoice/{session_id}')
print('Invoice status:', res3.status_code)
print(res3.text[:400])
