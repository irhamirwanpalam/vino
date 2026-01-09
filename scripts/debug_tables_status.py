from fastapi.testclient import TestClient
from main import app
c=TestClient(app)
res=c.get('/tables/status')
print('status', res.status_code)
print(res.text)
