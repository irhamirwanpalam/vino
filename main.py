from fastapi import FastAPI

from app.init_db import init_db
from app.seed import seed_initial_data

# import router SATU-SATU (anti circular import)
from app.routers.table_types import router as table_types_router
from app.routers.tables import router as tables_router
from app.routers.promos import router as promos_router
from app.routers.members import router as members_router
from app.routers.products import router as products_router
from app.routers.sessions import router as sessions_router
from app.routers.table_status import router as table_status_router
from app.routers.orders import router as orders_router
from app.routers.fnb import router as fnb_router
from app.routers.reports import router as reports_router
from app.routers.auth import router as auth_router
from app.routers.seed import router as seed_router
from app.routers.pricing import router as pricing_router
from app.routers.branding import router as branding_router
from app.routers.invoice import router as invoice_router
from app.routers.payments import router as payments_router
from app.routers.audit import router as audit_router
from app.routers import ui

app = FastAPI(title="Billing Billiard API")

# =====================
# REGISTER ROUTERS
# =====================
app.include_router(ui.router)

app.include_router(table_types_router)
app.include_router(tables_router)
app.include_router(promos_router)
app.include_router(members_router)
app.include_router(products_router)
app.include_router(sessions_router)
app.include_router(table_status_router)
app.include_router(orders_router)
app.include_router(fnb_router)
app.include_router(reports_router)
app.include_router(auth_router)
app.include_router(seed_router)
app.include_router(pricing_router)
app.include_router(branding_router)
app.include_router(invoice_router)
app.include_router(payments_router)
app.include_router(audit_router)

# =====================
# STARTUP
# =====================
@app.on_event("startup")
def on_startup():
    init_db()
    seed_initial_data()

# =====================
# BASIC ROUTES
# =====================
@app.get("/")
def home():
    return {"message": "Billing Billiard API jalan 🚀"}

@app.get("/cek-main")
def cek_main():
    return {"ok": True, "file": "main.py ini kepakai"}
