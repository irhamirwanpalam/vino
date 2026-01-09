from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DbSession
from datetime import datetime

from app.database import get_db
from app.models import Session as PlaySession, AuditLog
from app.auth import require_roles

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("/pay/{session_id}")
def pay_session(
    session_id: int,
    payload: dict,
    db: DbSession = Depends(get_db),
    user=Depends(require_roles("cashier", "owner")),
):
    """
    Payload contoh:
    {
      "method": "cash" | "transfer" | "qris"
    }
    """
    method = (payload.get("method") or "").lower()
    if method not in ("cash", "transfer", "qris"):
        raise HTTPException(400, "Metode pembayaran tidak valid")

    s = db.get(PlaySession, session_id)
    if not s:
        raise HTTPException(404, "Session tidak ditemukan")

    if s.payment_status == "paid":
        return {
            "message": "Session sudah dibayar",
            "session_id": s.id,
            "payment_method": s.payment_method,
            "paid_at": s.paid_at,
        }

    if s.status != "closed":
        raise HTTPException(400, "Session belum ditutup (close dulu billing)")

    s.payment_method = method
    s.payment_status = "paid"
    s.paid_at = datetime.utcnow()

    db.commit()
    db.refresh(s)

    try:
        db.add(AuditLog(actor=getattr(user, 'username', None), action='PAY_SESSION', object_type='session', object_id=s.id, note=f'method={method}'))
        db.commit()
    except Exception:
        db.rollback()

    return {
        "message": "Pembayaran berhasil",
        "session_id": s.id,
        "payment_method": s.payment_method,
        "payment_status": s.payment_status,
        "paid_at": s.paid_at,
        "total_amount": int(s.total_amount or 0),
    }
