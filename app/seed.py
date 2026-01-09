from sqlalchemy import select
from .database import SessionLocal
from .models import TableType, BilliardTable, Promo
from .models import Product
from .models import FnbItem


def seed_initial_data():
    db = SessionLocal()
    try:
        # table types
        type_7 = db.execute(select(TableType).where(TableType.name == "7feet")).scalar_one_or_none()
        if not type_7:
            type_7 = TableType(name="7feet", price_per_hour=10000, is_active=True)
            db.add(type_7)

        type_9 = db.execute(select(TableType).where(TableType.name == "9feet")).scalar_one_or_none()
        if not type_9:
            type_9 = TableType(name="9feet", price_per_hour=15000, is_active=True)
            db.add(type_9)

        db.commit()
        db.refresh(type_7)
        db.refresh(type_9)

        # promo default: 3+1
        p = db.execute(select(Promo).where(Promo.name == "Main 3 Gratis 1")).scalar_one_or_none()
        if not p:
            db.add(Promo(name="Main 3 Gratis 1", buy_hours=3, free_hours=1, is_active=True))
            db.commit()

        # Default meja slots: 25 meja (1-15 = 9feet, 16-25 = 7feet)
        for n in range(1, 26):
            existing = db.execute(select(BilliardTable).where(BilliardTable.table_number == n)).scalar_one_or_none()
            if not existing:
                default_type_id = type_9.id if n <= 15 else type_7.id
                db.add(BilliardTable(table_number=n, table_type_id=default_type_id, is_active=True))

        db.commit()

        # seed F&B items for demo/testing
        demo_fnb = [
            {"nama": "Es Teh Manis", "kategori": "DRINK", "harga": 5000, "stok": 50},
            {"nama": "Es Jeruk", "kategori": "DRINK", "harga": 5000, "stok": 40},
            {"nama": "Mie Goreng", "kategori": "FOOD", "harga": 10000, "stok": 30},
        ]
        for it in demo_fnb:
            exists = db.execute(select(FnbItem).where(FnbItem.nama == it['nama'])).scalar_one_or_none()
            if not exists:
                db.add(FnbItem(nama=it['nama'], kategori=it['kategori'], harga=it['harga'], stok=it['stok'], is_active=1))
        db.commit()

        # Seed some default products for F&B (so tests and UI have items)
        demo_products = [
            {"name": "Air Mineral", "price": 4000, "category": "DRINK", "is_active": True},
            {"name": "Es Teh Manis", "price": 5000, "category": "DRINK", "is_active": True},
            {"name": "Mie Goreng", "price": 10000, "category": "FOOD", "is_active": True},
        ]
        for dp in demo_products:
            existing_p = db.execute(select(Product).where(Product.name == dp["name"])) .scalar_one_or_none()
            if not existing_p:
                db.add(Product(name=dp["name"], price=dp["price"], stock=50, category=dp["category"], is_active=dp["is_active"]))
        db.commit()
    finally:
        db.close()
