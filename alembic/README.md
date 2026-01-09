Alembic migration helpers for this project.

Usage (local dev):

1. Install requirements (see requirements.txt)

```powershell
python -m pip install -r requirements.txt
```

2. Initialize DB (if not present):

```powershell
uvicorn main:app --reload
```

3. Create a new migration (autogenerate):

```powershell
alembic revision --autogenerate -m "describe change"
```

4. Apply migrations:

```powershell
alembic upgrade head
```

Note: `alembic.ini` points to `sqlite:///./billiard.db` by default. Modify if needed.
