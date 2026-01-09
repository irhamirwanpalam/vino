from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session as DbSession
from datetime import datetime

from app.database import get_db
from app.models import (
    BilliardTable,
    TableType,
    Session as PlaySession,
    FnbItem,
    FnbOrder,
    FnbOrderItem
)
from app.auth import require_roles

router = APIRouter(prefix="/seed", tags=["Seed / Demo"])



def ensure_fnb_items(db: DbSession):
    """Upsert item F&B untuk demo/testing (>= 20 item)."""
    demo_items = [
        {"nama": "Es Teh Manis", "kategori": "DRINK", "harga": 5000, "stok": 50},
        {"nama": "Es Jeruk", "kategori": "DRINK", "harga": 5000, "stok": 40},
        {"nama": "Kopi Hitam Murni", "kategori": "DRINK", "harga": 7000, "stok": 30},
        {"nama": "Kopi Hitam Sachet", "kategori": "DRINK", "harga": 5000, "stok": 60},
        {"nama": "Teh Hangat", "kategori": "DRINK", "harga": 4000, "stok": 40},
        {"nama": "Air Mineral", "kategori": "DRINK", "harga": 4000, "stok": 100},
        {"nama": "Soda Gembira", "kategori": "DRINK", "harga": 12000, "stok": 25},
        {"nama": "Susu Coklat", "kategori": "DRINK", "harga": 8000, "stok": 30},
        {"nama": "Lemon Tea", "kategori": "DRINK", "harga": 7000, "stok": 25},
        {"nama": "Es Kopi Susu", "kategori": "DRINK", "harga": 12000, "stok": 25},
        {"nama": "Mie Goreng", "kategori": "FOOD", "harga": 5000, "stok": 40},
        {"nama": "Mie Kuah", "kategori": "FOOD", "harga": 5000, "stok": 40},
        {"nama": "Mie Goreng Special", "kategori": "FOOD", "harga": 10000, "stok": 30},
        {"nama": "Mie Kuah Special", "kategori": "FOOD", "harga": 10000, "stok": 30},
        {"nama": "Ayam Geprek", "kategori": "FOOD", "harga": 15000, "stok": 25},
        {"nama": "Nasi Goreng", "kategori": "FOOD", "harga": 15000, "stok": 25},
        {"nama": "Kentang Goreng", "kategori": "SNACK", "harga": 12000, "stok": 30},
        {"nama": "Sosis Bakar", "kategori": "SNACK", "harga": 10000, "stok": 30},
        {"nama": "Roti Bakar", "kategori": "SNACK", "harga": 12000, "stok": 20},
        {"nama": "Kerupuk", "kategori": "SNACK", "harga": 3000, "stok": 80},
        {"nama": "Kacang", "kategori": "SNACK", "harga": 5000, "stok": 60},
    ]

    for it in demo_items:
        row = db.query(FnbItem).filter(FnbItem.nama == it["nama"]).first()
        if row:
            row.kategori = it["kategori"]
            row.harga = it["harga"]
            row.stok = max(int(row.stok or 0), int(it["stok"]))
            row.is_active = True
        else:
            db.add(FnbItem(
                nama=it["nama"],
                kategori=it["kategori"],
                harga=it["harga"],
                stok=it["stok"],
                is_active=True,
            ))
    db.commit()


@router.post("/demo")
def seed_demo(
    date: str,
    db: DbSession = Depends(get_db),
    owner=Depends(require_roles("owner"))
):
    """
    date format: YYYY-MM-DD
    Contoh: /seed/demo?date=2025-12-30
    """

    # =========================
    # VALIDASI TANGGAL
    # =========================
    try:
        seed_date = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        return {"error": "Format date harus YYYY-MM-DD"}

    # =========================
    # TABLE TYPE (AUTO)
    # =========================
    table_type = db.query(TableType).first()
    if not table_type:
        table_type = TableType(name="STANDARD", price_per_hour=50000)
        db.add(table_type)
        db.commit()
        db.refresh(table_type)

    # =========================
    # TABLE (AUTO)
    # =========================
    table = db.query(BilliardTable).first()
    if not table:
        table = BilliardTable(table_number=1, table_type_id=table_type.id)
        db.add(table)
        db.commit()
        db.refresh(table)

    # =========================
    # SESSION (CLOSED)
    # =========================
    session = PlaySession(
        table_id=table.id,
        input_hours=2,
        actual_hours=2,
        minutes_played=120,
        table_cost=table_type.price_per_hour * 2,
        total_amount=0,
        status="closed",
        start_time=seed_date,
        end_time=seed_date
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    # =========================
    # F&B ITEM (AUTO)
    # =========================
    item = db.query(FnbItem).first()
    if not item:
        item = FnbItem(
            nama="Es Teh Manis",
            harga=5000,
            stok=100,
            kategori="DRINK",
            is_active=1
        )
        db.add(item)
        db.commit()
        db.refresh(item)

    # =========================
    # F&B ORDER (PAID)
    # =========================
    order = FnbOrder(
        billing_id=session.id,
        total=item.harga * 2,
        status="paid",
        created_at=seed_date
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    db.add(FnbOrderItem(
        fnb_order_id=order.id,
        fnb_item_id=item.id,
        qty=2,
        harga=item.harga,
        subtotal=item.harga * 2
    ))

    # =========================
    # UPDATE TOTAL SESSION
    # =========================
    session.total_amount = session.table_cost + order.total
    db.commit()

    return {
        "message": "SEED DEMO OK",
        "date": date,
        "session_id": session.id,
        "table_cost": session.table_cost,
        "fnb_total": order.total,
        "grand_total": session.total_amount
    }


@router.post("/fnb")
def seed_fnb(
    db: DbSession = Depends(get_db),
    owner=Depends(require_roles("owner")),
):
    """Seed item F&B saja (tanpa buat session demo)."""
    ensure_fnb_items(db)
    return {"ok": True, "message": "F&B items seeded/updated."}

