import math
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session as DbSession

from app.database import get_db
from app.models import (
    Session as PlaySession,
    BilliardTable,
    Promo,
    Member,
    PricingRule,
    FnbOrder,   # penting untuk close session
    Order,      # include legacy Order totals when closing
    AuditLog,
)
from app.models import TableType

from app.schemas import SessionOut, SessionStartIn, SessionStartHoursIn

router = APIRouter(prefix="/sessions", tags=["Sessions / Billing"])


# =========================
# HELPERS
# =========================
def apply_promo_hours(input_hours: int, promo: Promo | None) -> int:
    if not promo or not promo.is_active:
        return input_hours
    kelipatan = input_hours // promo.buy_hours
    bonus = kelipatan * promo.free_hours
    return input_hours + bonus


def calc_discount(base_cost: int, discount_percent: int) -> tuple[int, int]:
    dp = max(0, min(100, discount_percent))
    disc = int(round(base_cost * (dp / 100.0)))
    total = max(0, base_cost - disc)
    return disc, total


def get_effective_price_per_hour(
    db: DbSession,
    table_type_id: int,
    start_time: datetime,
    base_price: int
) -> int:
    """
    Rule dicari berdasarkan:
    table_type_id + day_of_week + jam start_time
    (Simple & stabil untuk POS)
    """
    dow = start_time.weekday()  # 0=Mon..6=Sun
    hour = start_time.hour

    rule = (
        db.query(PricingRule)
        .filter(
            PricingRule.is_active == True,
            PricingRule.table_type_id == table_type_id,
            PricingRule.day_of_week == dow,
            PricingRule.start_hour <= hour,
            PricingRule.end_hour >= hour,
        )
        .order_by(PricingRule.id.desc())
        .first()
    )

    if not rule:
        return base_price

    if rule.override_price_per_hour and rule.override_price_per_hour > 0:
        return int(rule.override_price_per_hour)

    return int(base_price * (rule.multiplier_percent / 100.0))


# =========================
# ENDPOINTS
# =========================
@router.get("/open", response_model=list[SessionOut])
def list_open_sessions(db: DbSession = Depends(get_db)):
    q = select(PlaySession).where(PlaySession.status == "open").order_by(PlaySession.start_time.desc())
    return db.execute(q).scalars().all()


@router.post("/start", response_model=SessionOut)
def start_session(payload: SessionStartIn, db: DbSession = Depends(get_db)):
    table = db.execute(
        select(BilliardTable).where(BilliardTable.table_number == payload.table_number)
    ).scalar_one_or_none()
    if not table:
        raise HTTPException(status_code=404, detail="Meja tidak ditemukan")
    if not table.is_active:
        raise HTTPException(status_code=400, detail="Meja nonaktif")

    existing = db.execute(
        select(PlaySession).where(PlaySession.table_id == table.id, PlaySession.status == "open")
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=400, detail="Meja sedang berjalan (billing open)")

    member = None
    if payload.member_id is not None:
        member = db.get(Member, payload.member_id)
        if not member or not member.is_active:
            raise HTTPException(status_code=404, detail="Member tidak ditemukan / nonaktif")

    s = PlaySession(
        table_id=table.id,
        start_time=datetime.utcnow(),
        status="open",
        promo_id=None,
        input_hours=0,
        actual_hours=0,
        member_id=member.id if member else None,
        discount_percent=member.discount_percent if member else 0,
        discount_amount=0,
        minutes_played=0,
        table_cost=0,
        total_amount=0,
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.post("/start-hours", response_model=SessionOut)
def start_session_hours(payload: SessionStartHoursIn, db: DbSession = Depends(get_db)):
    table = db.execute(
        select(BilliardTable).where(BilliardTable.table_number == payload.table_number)
    ).scalar_one_or_none()
    if not table:
        raise HTTPException(status_code=404, detail="Meja tidak ditemukan")
    if not table.is_active:
        raise HTTPException(status_code=400, detail="Meja nonaktif")

    existing = db.execute(
        select(PlaySession).where(PlaySession.table_id == table.id, PlaySession.status == "open")
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=400, detail="Meja sedang berjalan (billing open)")

    promo = None
    if payload.promo_id is not None:
        promo = db.get(Promo, payload.promo_id)
        if not promo:
            raise HTTPException(status_code=404, detail="Promo tidak ditemukan")

    member = None
    if payload.member_id is not None:
        member = db.get(Member, payload.member_id)
        if not member or not member.is_active:
            raise HTTPException(status_code=404, detail="Member tidak ditemukan / nonaktif")

    actual = apply_promo_hours(payload.input_hours, promo)

    s = PlaySession(
        table_id=table.id,
        promo_id=promo.id if promo else None,
        input_hours=payload.input_hours,
        actual_hours=actual,
        start_time=datetime.utcnow(),
        status="open",
        member_id=member.id if member else None,
        discount_percent=member.discount_percent if member else 0,
        discount_amount=0,
        minutes_played=0,
        table_cost=0,
        total_amount=0,
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.post("/stop/{session_id}", response_model=SessionOut)
def stop_session(session_id: int, db: DbSession = Depends(get_db)):
    s = db.get(PlaySession, session_id)
    if not s:
        raise HTTPException(status_code=404, detail="Session tidak ditemukan")
    if s.status != "open":
        raise HTTPException(status_code=400, detail="Session sudah ditutup")

    # pastikan table kebaca
    table = db.get(BilliardTable, s.table_id)
    if not table:
        raise HTTPException(status_code=404, detail="Meja tidak ditemukan")

    s.end_time = datetime.utcnow()

    # hitung biaya meja
    if s.actual_hours and s.actual_hours > 0:
        # get base price per hour defensively
        base_price = None
        try:
            base_price = getattr(table.table_type, 'price_per_hour', None)
        except Exception:
            base_price = None
        if base_price is None and getattr(table, 'table_type_id', None) is not None:
            tt = db.get(TableType, table.table_type_id)
            base_price = getattr(tt, 'price_per_hour', None) if tt is not None else None
        if base_price is None:
            raise HTTPException(status_code=500, detail='Table type pricing not configured')
        price_per_hour = get_effective_price_per_hour(
            db,
            table.table_type_id,
            s.start_time,
            base_price
        )
        s.table_cost = int(s.actual_hours * price_per_hour)
        s.minutes_played = 0
    else:
        delta = s.end_time - s.start_time
        total_minutes = max(0, math.ceil(delta.total_seconds() / 60))
        s.minutes_played = total_minutes

        base_price = None
        try:
            base_price = getattr(table.table_type, 'price_per_hour', None)
        except Exception:
            base_price = None
        if base_price is None and getattr(table, 'table_type_id', None) is not None:
            tt = db.get(TableType, table.table_type_id)
            base_price = getattr(tt, 'price_per_hour', None) if tt is not None else None
        if base_price is None:
            raise HTTPException(status_code=500, detail='Table type pricing not configured')
        price_per_hour = get_effective_price_per_hour(
            db,
            table.table_type_id,
            s.start_time,
            base_price
        )
        per_minute = price_per_hour / 60
        s.table_cost = int(math.ceil(per_minute * total_minutes))

    # diskon member
    s.discount_amount, s.total_amount = calc_discount(s.table_cost, s.discount_percent)

    # tutup session
    s.status = "closed"
    db.commit()
    db.refresh(s)
    return s


@router.post("/stop-by-table/{table_number}", response_model=SessionOut)
def stop_by_table_number(table_number: int, db: DbSession = Depends(get_db)):
    table = db.execute(
        select(BilliardTable).where(BilliardTable.table_number == table_number)
    ).scalar_one_or_none()
    if not table:
        raise HTTPException(status_code=404, detail="Meja tidak ditemukan")

    s = db.execute(
        select(PlaySession).where(PlaySession.table_id == table.id, PlaySession.status == "open")
    ).scalar_one_or_none()
    if not s:
        raise HTTPException(status_code=400, detail="Meja tidak sedang berjalan (tidak ada session open)")

    return stop_session(s.id, db)


@router.post("/{session_id}/close")
def close_session(session_id: int, db: DbSession = Depends(get_db)):
    """
    Close final bill: meja + F&B(open) -> total_amount final, dan F&B open jadi paid.
    Aman dipanggil berulang:
    - kalau session masih open -> stop dulu
    - kalau session sudah closed -> tetap boleh hitung final + set paid
    """
    try:
        session = db.get(PlaySession, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session tidak ditemukan")

        # kalau masih open, stop dulu untuk hitung meja+diskon
        if session.status == "open":
            stopped = stop_session(session_id, db)  # sudah commit
        else:
            stopped = session

        table_total = int(stopped.table_cost or 0)
        discount = int(stopped.discount_amount or 0)
        after_discount = max(0, table_total - discount)


        # ambil FnbOrder open (jika ada) dan hitung total dengan defensif
        fnb_order = (
            db.query(FnbOrder)
            .filter(FnbOrder.billing_id == stopped.id, FnbOrder.status == "open")
            .order_by(FnbOrder.id.desc())
            .first()
        )
        fnb_total = 0
        if fnb_order:
            fnb_total = getattr(fnb_order, 'total', None)
            if fnb_total is None:
                fnb_total = getattr(fnb_order, 'total_amount', None)
            if fnb_total is None:
                try:
                    fnb_total = sum((getattr(it, 'subtotal', 0) or 0) for it in getattr(fnb_order, 'items', []) )
                except Exception:
                    fnb_total = 0
            fnb_total = int(fnb_total or 0)

        # ambil legacy Order (router `orders.py`) jika ada dan jumlahkan totalnya
        try:
            # use SUM to avoid loading many rows
            orders_total = int(db.query(func.coalesce(func.sum(Order.total), 0)).filter(Order.session_id == stopped.id, Order.status == 'open').scalar() or 0)
            # collect order ids to mark later
            orders_ids = [r[0] for r in db.query(Order.id).filter(Order.session_id == stopped.id, Order.status == 'open').all()]
            # mark orders as locked/paid later
            for oid in orders_ids:
                o = db.get(Order, oid)
                if o:
                    o.status = 'locked'
        except Exception:
            orders_total = 0
            orders_ids = []

        grand_total = int(after_discount + fnb_total + orders_total)

        # set total_amount final
        stopped.total_amount = grand_total

        # set fnb paid and legacy orders to paid/locked
        if fnb_order:
            fnb_order.status = "paid"
        try:
            for oid in orders_ids:
                o = db.get(Order, oid)
                if o:
                    o.status = 'paid'
        except Exception:
            pass

        db.commit()
        db.refresh(stopped)
        try:
            db.add(AuditLog(actor=None, action='CLOSE_SESSION', object_type='session', object_id=stopped.id, note=f'grand_total={grand_total}'))
            db.commit()
        except Exception:
            db.rollback()

        return {
            "message": "Close bill OK",
            "session_id": stopped.id,
            "table_total": table_total,
            "discount_amount": discount,
            "table_after_discount": after_discount,
            "fnb_total": fnb_total,
            "fnb_order_id": fnb_order.id if fnb_order else None,
            "orders_total": orders_total,
            "orders_ids": orders_ids,
            "grand_total": grand_total,
            "status": stopped.status,
        }

    except HTTPException:
        raise
    except Exception as e:
        # supaya errornya kebaca (bukan 500 gelap)
        raise HTTPException(status_code=500, detail=f"Close bill error: {type(e).__name__} - {str(e)}")


# =========================
# NAKAL MODE #2:
# AUTO WARNING + AUTO CLOSE (POLLING)
# =========================
@router.get("/live-status")
def live_status(db: DbSession = Depends(get_db)):
    """
    Return list session open + info remaining.
    Warning default: 5 menit sebelum habis (untuk session HOURS).
    """
    now = datetime.utcnow()

    open_sessions = db.execute(
        select(PlaySession).where(PlaySession.status == "open").order_by(PlaySession.start_time.asc())
    ).scalars().all()

    result = []
    for s in open_sessions:
        remaining_minutes = None
        should_warn = False
        is_expired = False
        expected_end = None

        if s.actual_hours and s.actual_hours > 0:
            expected_end = s.start_time + timedelta(hours=int(s.actual_hours))
            remaining_seconds = (expected_end - now).total_seconds()
            remaining_minutes = int(math.ceil(remaining_seconds / 60))

            if remaining_minutes <= 0:
                is_expired = True
            elif remaining_minutes <= 5:
                should_warn = True

        result.append({
            "session_id": s.id,
            "table_id": s.table_id,
            "start_time": s.start_time,
            "actual_hours": s.actual_hours,
            "expected_end": expected_end,
            "remaining_minutes": remaining_minutes,
            "should_warn_5_min": should_warn,
            "is_expired": is_expired,
        })

    return {"now": now, "count": len(result), "sessions": result}


@router.post("/auto-tick")
def auto_tick(payload: dict | None = None, db: DbSession = Depends(get_db)):
    """
    Endpoint yang dipanggil kasir/UI tiap 30-60 detik.
    - warning_minutes default 5
    - auto close jika sudah habis (remaining <= 0)
    NOTE: hanya memproses session yang "HOURS" (actual_hours > 0)
    """
    if payload is None:
        payload = {}

    warning_minutes = int(payload.get("warning_minutes") or 5)

    now = datetime.utcnow()
    open_sessions = db.execute(
        select(PlaySession).where(PlaySession.status == "open")
    ).scalars().all()

    warnings = []
    closed = []

    for s in open_sessions:
        if not (s.actual_hours and s.actual_hours > 0):
            continue

        expected_end = s.start_time + timedelta(hours=int(s.actual_hours))
        remaining_seconds = (expected_end - now).total_seconds()
        remaining_minutes = int(math.ceil(remaining_seconds / 60))

        if remaining_minutes <= 0:
            res = close_session(s.id, db)
            closed.append({
                "session_id": s.id,
                "table_id": s.table_id,
                "expected_end": expected_end,
                "result": res
            })
        elif remaining_minutes <= warning_minutes:
            warnings.append({
                "session_id": s.id,
                "table_id": s.table_id,
                "expected_end": expected_end,
                "remaining_minutes": remaining_minutes
            })

    return {
        "now": now,
        "warning_minutes": warning_minutes,
        "warnings": warnings,
        "closed": closed
    }
