**Repository Overview**

- **Type:** Small FastAPI monolith (Python + SQLAlchemy + a self-contained HTML cashier UI)
- **Entrypoint:** `main.py` mounts routers from `app/routers/` and runs startup `init_db()` + `seed_initial_data()`.
- **DB:** SQLite (file `billiard.db` in repo root) via `app/database.py` (`DATABASE_URL = "sqlite:///./billiard.db"`).

**High-level architecture & dataflow**

- HTTP API (FastAPI) implements domain routes in `app/routers/` (e.g. `sessions`, `orders`, `payments`, `invoice`).
- Models live in `app/models.py` (tables, sessions, orders, F&B, pricing, branding, users).
- DB session dependency is `get_db()` in `app/database.py`; some routers call `SessionLocal` directly.
- Startup: `main.py` calls `init_db()` (creates tables) and `seed_initial_data()` (initial data).
- Frontend: `app/templates/kasir.html` is a standalone cashier UI that communicates with the API (stores a Bearer token for protected F&B calls).

**Why this structure (practical notes for modification)**

- Routers are imported explicitly in `main.py` to avoid circular imports — follow this pattern when adding routers.
- The code emphasizes defensive behavior for public HTML endpoints (see `app/routers/invoice.py`) — avoid raising raw 500s for simple rendering endpoints.
- Money amounts are stored as integers (Rupiah). Keep arithmetic on ints and format for display.

**Developer workflows / commands**

- Run local dev server: `uvicorn main:app --reload`. Server will create `billiard.db` and run seed on startup.
- Reset DB: stop server, delete `billiard.db` in the repo root, restart server to recreate tables and re-seed.

**Project-specific conventions & patterns**

- UI and messages are Indonesian — new user-facing strings should follow this for consistency.
- Endpoints often return friendly error messages (Indonesian). Follow existing message style and status codes.
- Session lifecycle is canonical: `start` / `start-hours` / `stop` / `close`. `close` is safe to call repeatedly.
- Pricing rules are time-based; logic is in `app/routers/sessions.py` (`get_effective_price_per_hour`).
- `invoice.py` uses a defensive import pattern (tries multiple model names). Use similar techniques when supporting external data shape differences.

**Key integration examples**

- Start session: POST `/sessions/start` body: `{"table_number":3}`
- Start hours package: POST `/sessions/start-hours` body: `{"table_number":3, "input_hours":2, "promo_id":1}`
- Stop session: POST `/sessions/stop/{session_id}`
- Close bill: POST `/sessions/{session_id}/close` (aggregates table + F&B and marks F&B paid)
- Add F&B item: POST `/orders/add-item` params/body: `session_id`, `product_id`, `qty`
- Pay: POST `/payments/pay/{session_id}` body: `{ "method": "cash" }` (method must be `cash|transfer|qris`)
- Invoice HTML: GET `/invoice/{session_id}` (returns defensive HTML; formatting helper `_fmt_rp` present)

**Files to inspect when changing behavior**

- `main.py` — router registration and startup
- `app/models.py` — DB schema and field names
- `app/database.py`, `app/init_db.py` — DB connection and table creation
- `app/routers/sessions.py` — billing lifecycle and pricing rules
- `app/routers/orders.py` and `app/routers/payments.py` — F&B order & payment flows
- `app/routers/invoice.py` — HTML rendering patterns and formatting helpers
- `app/templates/kasir.html` — frontend expectations, example API call patterns, required headers (Bearer token)

**Auth & tokens**

- The UI stores a Bearer token and sends it for F&B and protected actions. Role checks use `app/auth.py` (`require_roles`). Inspect that file before changing auth rules.

If you want, I can:
- merge content with an existing `.github/copilot-instructions.md` if you have one elsewhere.

---

**Practical curl examples**

Note: server runs at `http://127.0.0.1:8000` by default when started with `uvicorn main:app --reload`.

- Start a new open session (per-minute):

```bash
curl -s -X POST http://127.0.0.1:8000/sessions/start \
	-H "Content-Type: application/json" \
	-d '{"table_number":3}' | jq
```

- Start a hours package session (promo optional):

```bash
curl -s -X POST http://127.0.0.1:8000/sessions/start-hours \
	-H "Content-Type: application/json" \
	-d '{"table_number":3, "input_hours":2, "promo_id":1}' | jq
```

- Stop a session:

```bash
curl -s -X POST http://127.0.0.1:8000/sessions/stop/12 | jq
```

- Close bill (aggregates table + F&B):

```bash
curl -s -X POST http://127.0.0.1:8000/sessions/12/close | jq
```

- Add F&B item (requires Bearer token if route protected by roles):

```bash
curl -s -X POST "http://127.0.0.1:8000/orders/add-item?session_id=12&product_id=5&qty=2" \
	-H "Authorization: Bearer <TOKEN>" \
	-H "Content-Type: application/json" | jq
```

- Pay session:

```bash
curl -s -X POST http://127.0.0.1:8000/payments/pay/12 \
	-H "Content-Type: application/json" \
	-d '{"method":"cash"}' | jq
```

- Get invoice HTML (open in browser):

```bash
# open in default browser (Linux/macOS)
xdg-open "http://127.0.0.1:8000/invoice/12"
```

**Short CONTRIBUTING (what AI agents should follow)**

- Keep user-facing text Indonesian for UI and API error messages.
- Avoid changing router import order in `main.py`; add routers by importing and calling `app.include_router(...)` in the same explicit style.
- Preserve integer money handling — do not switch to floats; use `_fmt_rp` or similar helpers for display.
- Defensive public HTML endpoints: return helpful HTML rather than raising raw 500s (see `app/routers/invoice.py`).
- Database changes: there is no migration tool configured. Add migrations (Alembic) or document manual steps when altering `app/models.py`.

---

Jika sudah cocok, saya bisa juga menambahkan contoh `curl` untuk token-based F&B flows atau membuat file `CONTRIBUTING.md` terpisah. Mau saya tambahkan juga? 
