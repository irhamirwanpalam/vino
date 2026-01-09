Billiard Billing — local dev

Quick start (Windows)

1. Create a virtualenv and install deps:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

2. Run the server (creates `billiard.db` and seeds initial data):

```powershell
uvicorn main:app --reload
```

3. Seed demo F&B (requires owner token):

```powershell
# use UI or admin endpoints to create owner user, or use scripts/create_token_sqlite.py
python scripts\create_token_sqlite.py
```

4. Smoke tests (manual via PowerShell):

```powershell
# start session
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/sessions/start' -Body '{"table_number":1}' -ContentType 'application/json'
# add product
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/orders/add-item?session_id=1&product_id=1&qty=2'
# close
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/sessions/1/close'
```

Notes
- Money amounts stored as integers (Rupiah). Do not switch to floats.
- To run the included pytest tests, install `pytest` in the same Python interpreter used for the app and then run `python -m pytest`.

Files I added/changed
- `app/routers/orders.py` — fix for `add-item` and `lock` logic
- `scripts/fix_db_schema.py` — helper script to add missing columns to SQLite
- `scripts/create_token_sqlite.py` — helper to create/print a demo JWT-like token
- `tests/test_smoke.py` — pytest integration test (requires pytest)
- `scripts/run_smoke_no_pytest.py` — HTTP TestClient smoke runner (needs same env as app)

If you want, I can:
- Add CI (GitHub Actions) to run tests and linters
- Implement inventory stock decrement when adding F&B orders
- Create a proper `requirements.txt` or `pyproject.toml`
