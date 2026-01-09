from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DbSession
from sqlalchemy import desc

from app.database import get_db
from app.models import FnbItem, FnbOrder, FnbOrderItem, FnbStockLog
from app.auth import require_roles

router = APIRouter(prefix="/fnb", tags=["F&B"])


# =========================
# INVENTORY: LOW STOCK (OWNER)
# =========================
@router.get("/low-stock")
def low_stock(min: int = 5, db: DbSession = Depends(get_db), owner=Depends(require_roles("owner"))):
    if min < 0:
        raise HTTPException(400, "min tidak boleh negatif")

    items = (
        db.query(FnbItem)
        .filter(FnbItem.is_active == 1, FnbItem.stok <= min)
        .order_by(FnbItem.stok.asc(), FnbItem.nama.asc())
        .all()
    )
    return {"min": min, "count": len(items), "items": items}


# =========================
# ITEMS (MENU) (KASIR+OWNER)
# =========================
@router.get("/items")
def list_items(db: DbSession = Depends(get_db), user=Depends(require_roles("cashier", "owner"))):
    return (
        db.query(FnbItem)
        .filter(FnbItem.is_active == 1)
        .order_by(FnbItem.kategori.asc().nulls_last(), FnbItem.nama.asc())
        .all()
    )


@router.post("/items")
def create_item(payload: dict, db: DbSession = Depends(get_db), owner=Depends(require_roles("owner"))):
    nama = (payload.get("nama") or "").strip()
    if not nama:
        raise HTTPException(400, "nama wajib diisi")

    harga = int(payload.get("harga") or 0)
    stok = int(payload.get("stok") or 0)
    kategori = payload.get("kategori")

    item = FnbItem(nama=nama, harga=harga, stok=stok, kategori=kategori, is_active=1)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/items/{item_id}")
def update_item(item_id: int, payload: dict, db: DbSession = Depends(get_db), owner=Depends(require_roles("owner"))):
    item = db.query(FnbItem).filter(FnbItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Item tidak ditemukan")

    if "nama" in payload:
        item.nama = (payload.get("nama") or "").strip() or item.nama
    if "harga" in payload:
        item.harga = int(payload.get("harga") or 0)
    if "stok" in payload:
        item.stok = int(payload.get("stok") or 0)
    if "kategori" in payload:
        item.kategori = payload.get("kategori")
    if "is_active" in payload:
        item.is_active = int(payload.get("is_active") or 0)

    db.commit()
    db.refresh(item)
    return item


# =========================
# INVENTORY: RESTOCK + LOG (OWNER)
# =========================
@router.post("/items/{item_id}/restock")
def restock_item(item_id: int, payload: dict, db: DbSession = Depends(get_db), owner=Depends(require_roles("owner"))):
    qty = int(payload.get("qty") or 0)
    note = payload.get("note")

    if qty <= 0:
        raise HTTPException(400, "qty harus > 0")

    item = db.query(FnbItem).filter(FnbItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Item tidak ditemukan")

    item.stok += qty
    db.add(FnbStockLog(fnb_item_id=item.id, qty=qty, action="RESTOCK", note=note))

    db.commit()
    db.refresh(item)
    return {"message": "OK", "item_id": item.id, "stok_sekarang": item.stok}


@router.get("/items/{item_id}/stock-logs")
def stock_logs(item_id: int, limit: int = 50, db: DbSession = Depends(get_db), owner=Depends(require_roles("owner"))):
    if limit <= 0:
        limit = 50

    if not db.query(FnbItem).filter(FnbItem.id == item_id).first():
        raise HTTPException(404, "Item tidak ditemukan")

    logs = (
        db.query(FnbStockLog)
        .filter(FnbStockLog.fnb_item_id == item_id)
        .order_by(desc(FnbStockLog.id))
        .limit(limit)
        .all()
    )
    return {"item_id": item_id, "limit": limit, "logs": logs}


# =========================
# CART / ORDER (KASIR+OWNER)
# =========================
@router.post("/orders")
def get_or_create_open_order(payload: dict, db: DbSession = Depends(get_db), user=Depends(require_roles("cashier", "owner"))):
    billing_id = payload.get("billing_id")
    if not billing_id:
        raise HTTPException(400, "billing_id wajib")

    order = db.query(FnbOrder).filter(FnbOrder.billing_id == int(billing_id), FnbOrder.status == "open").first()
    if order:
        return order

    order = FnbOrder(billing_id=int(billing_id), total=0, status="open")
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


@router.get("/orders/by-billing/{billing_id}")
def get_open_order_by_billing(billing_id: int, db: DbSession = Depends(get_db), user=Depends(require_roles("cashier", "owner"))):
    order = db.query(FnbOrder).filter(FnbOrder.billing_id == billing_id, FnbOrder.status == "open").first()
    if not order:
        raise HTTPException(404, "Order F&B open belum ada")
    return order


@router.get("/orders/{order_id}/items")
def list_order_items(order_id: int, db: DbSession = Depends(get_db), user=Depends(require_roles("cashier", "owner"))):
    # return enriched items with menu name to simplify frontend
    items = (
        db.query(FnbOrderItem)
        .filter(FnbOrderItem.fnb_order_id == order_id)
        .order_by(desc(FnbOrderItem.id))
        .all()
    )
    out = []
    for it in items:
        menu = db.query(FnbItem).filter(FnbItem.id == it.fnb_item_id).first()
        out.append({
            "id": it.id,
            "fnb_item_id": it.fnb_item_id,
            "nama": getattr(menu, "nama", None),
            "qty": it.qty,
            "harga": it.harga,
            "subtotal": it.subtotal,
        })
    return out


@router.post("/orders/{order_id}/items")
def add_item_to_order(order_id: int, payload: dict, db: DbSession = Depends(get_db), user=Depends(require_roles("cashier", "owner"))):
    order = db.query(FnbOrder).filter(FnbOrder.id == order_id).first()
    if not order or order.status != "open":
        raise HTTPException(400, "Order tidak valid / sudah ditutup")

    fnb_item_id = payload.get("fnb_item_id")
    qty = int(payload.get("qty") or 0)
    if not fnb_item_id or qty <= 0:
        raise HTTPException(400, "fnb_item_id dan qty wajib benar")

    item = db.query(FnbItem).filter(FnbItem.id == int(fnb_item_id), FnbItem.is_active == 1).first()
    if not item:
        raise HTTPException(404, "Item F&B tidak ditemukan")
    if item.stok < qty:
        raise HTTPException(400, "Stok tidak cukup")

    harga = item.harga
    subtotal = harga * qty

    db.add(FnbOrderItem(fnb_order_id=order.id, fnb_item_id=item.id, qty=qty, harga=harga, subtotal=subtotal))

    item.stok -= qty
    order.total += subtotal
    db.add(FnbStockLog(fnb_item_id=item.id, qty=-qty, action="SALE", note=f"OrderID:{order.id}"))

    db.commit()
    return {"message": "OK", "order_id": order.id, "added_subtotal": subtotal, "order_total": order.total}


@router.delete("/orders/{order_id}/items/{order_item_id}")
def remove_item_from_order(order_id: int, order_item_id: int, db: DbSession = Depends(get_db), user=Depends(require_roles("cashier", "owner"))):
    order = db.query(FnbOrder).filter(FnbOrder.id == order_id).first()
    if not order or order.status != "open":
        raise HTTPException(400, "Order tidak valid / sudah ditutup")

    oi = db.query(FnbOrderItem).filter(FnbOrderItem.id == order_item_id, FnbOrderItem.fnb_order_id == order_id).first()
    if not oi:
        raise HTTPException(404, "Item order tidak ditemukan")

    item = db.query(FnbItem).filter(FnbItem.id == oi.fnb_item_id).first()
    if item:
        item.stok += oi.qty
        db.add(FnbStockLog(fnb_item_id=item.id, qty=oi.qty, action="RETURN", note=f"RemoveOrderItem:{oi.id}"))

    order.total -= oi.subtotal
    db.delete(oi)
    db.commit()
    return {"message": "OK", "order_id": order.id, "order_total": order.total}
