from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DbSession
from sqlalchemy import select

from app.database import get_db
from app.models import Order, OrderItem, Session as PlaySession, Product, AuditLog

router = APIRouter(prefix="/orders", tags=["Orders (F&B)"])


# use shared `get_db` dependency from app.database for consistency


@router.post("/add-item")
def add_item(session_id: int, product_id: int, qty: int = 1, db: DbSession = Depends(get_db)):
    session = db.get(PlaySession, session_id)
    if not session or session.status != "open":
        raise HTTPException(400, "Session tidak aktif")

    order = db.execute(
        select(Order).where(Order.session_id == session_id)
    ).scalar_one_or_none()

    if not order:
        order = Order(session_id=session_id)
        db.add(order)
        db.commit()
        db.refresh(order)

    # use `status` on Order (model uses `status`, not `is_locked`)
    if order.status != "open":
        raise HTTPException(400, "Order sudah dikunci atau tidak bisa diubah")

    product = db.get(Product, product_id)
    if not product or not product.is_active:
        raise HTTPException(404, "Produk tidak ditemukan")

    # check product stock (if column available)
    try:
        prod_stock = int(getattr(product, 'stock', 0) or 0)
    except Exception:
        prod_stock = 0

    if prod_stock > 0 and prod_stock < int(qty):
        raise HTTPException(400, "Stok produk tidak cukup")

    subtotal = int(product.price * max(1, int(qty)))
    item = OrderItem(
        order_id=order.id,
        product_id=product.id,
        qty=qty,
        price=product.price,
        subtotal=subtotal,
    )
    db.add(item)

    # decrement stock if applicable
    try:
        if hasattr(product, 'stock'):
            product.stock = max(0, int(product.stock or 0) - int(qty))
            db.add(product)
    except Exception:
        pass

    # update order total
    order.total = int((order.total or 0) + subtotal)

    db.commit()
    db.refresh(order)

    return {"message": "Item ditambahkan", "order_id": order.id}


@router.post("/lock/{session_id}")
def lock_order(session_id: int, db: DbSession = Depends(get_db)):
    order = db.execute(
        select(Order).where(Order.session_id == session_id)
    ).scalar_one_or_none()

    if not order:
        raise HTTPException(404, "Order belum ada")

    order.status = "locked"
    db.commit()
    try:
        db.add(AuditLog(actor=None, action='LOCK_ORDER', object_type='order', object_id=order.id, note=f'session_id={session_id}'))
        db.commit()
    except Exception:
        db.rollback()
    return {"message": "Order dikunci"}


@router.get("/{session_id}/items")
def list_legacy_order_items(session_id: int, db: DbSession = Depends(get_db)):
    # return items for the legacy Order model, enriched with product name
    order = db.execute(select(Order).where(Order.session_id == session_id)).scalar_one_or_none()
    if not order:
        return []
    items = db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
    out = []
    for it in items:
        prod = db.get(Product, it.product_id)
        out.append({
            "id": it.id,
            "product_id": it.product_id,
            "product_name": getattr(prod, "name", None),
            "qty": it.qty,
            "price": it.price,
            "subtotal": it.subtotal,
        })
    return out
