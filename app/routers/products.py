from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Product
from app.schemas import ProductOut, ProductCreate, ProductUpdate

router = APIRouter(prefix="/products", tags=["Products (F&B)"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/{product_id}/restock")
def restock_product(product_id: int, payload: dict, db: Session = Depends(get_db)):
    qty = int(payload.get("qty") or 0)
    note = payload.get("note")
    if qty <= 0:
        raise HTTPException(status_code=400, detail="qty harus > 0")

    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")

    # update stock
    p.stock = int((p.stock or 0)) + qty
    # create log if model available
    try:
        from app.models import ProductStockLog
        db.add(ProductStockLog(product_id=p.id, qty=qty, action="RESTOCK", note=note))
    except Exception:
        pass

    db.commit()
    db.refresh(p)
    return {"message": "OK", "product_id": p.id, "stock_now": p.stock}


@router.get("/{product_id}/stock-logs")
def product_stock_logs(product_id: int, limit: int = 50, db: Session = Depends(get_db)):
    if limit <= 0:
        limit = 50

    try:
        from app.models import ProductStockLog
    except Exception:
        raise HTTPException(status_code=404, detail="Stock log model not available")

    q = db.query(ProductStockLog).filter(ProductStockLog.product_id == product_id).order_by(ProductStockLog.id.desc()).limit(limit).all()
    return {"product_id": product_id, "limit": limit, "logs": q}


@router.get("/", response_model=list[ProductOut])
def list_products(db: Session = Depends(get_db), active_only: bool = True):
    q = select(Product).order_by(Product.category, Product.name)
    items = db.execute(q).scalars().all()
    if active_only:
        items = [p for p in items if p.is_active]
    return items


@router.post("/", response_model=ProductOut)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    exists = db.execute(select(Product).where(Product.name == payload.name)).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="Nama produk sudah ada")

    p = Product(
        name=payload.name,
        price=payload.price,
        category=payload.category,
        is_active=payload.is_active
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@router.put("/{product_id}", response_model=ProductOut)
def update_product(product_id: int, payload: ProductUpdate, db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")

    if payload.name is not None and payload.name != p.name:
        exists = db.execute(select(Product).where(Product.name == payload.name)).scalar_one_or_none()
        if exists:
            raise HTTPException(status_code=400, detail="Nama produk sudah ada")

    if payload.name is not None:
        p.name = payload.name
    if payload.price is not None:
        p.price = payload.price
    if payload.category is not None:
        p.category = payload.category
    if payload.is_active is not None:
        p.is_active = payload.is_active

    db.commit()
    db.refresh(p)
    return p
