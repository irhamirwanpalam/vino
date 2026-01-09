from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session as DbSession
from sqlalchemy import func, desc
from datetime import datetime, timedelta
import io
import csv

from app.database import get_db
from app.models import Session as PlaySession, FnbOrder, FnbOrderItem, FnbItem
from app.auth import require_roles

router = APIRouter(prefix="/reports", tags=["Reports"])


# =========================
# UTIL
# =========================
def _validate_date(d: str) -> str:
    if len(d) != 10 or d[4] != "-" or d[7] != "-":
        raise HTTPException(400, "Format date harus YYYY-MM-DD")
    try:
        datetime.strptime(d, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(400, "Tanggal tidak valid")
    return d


def _day_range(date_str: str):
    day_start = datetime.strptime(date_str, "%Y-%m-%d")
    day_end = day_start + timedelta(days=1)
    return day_start, day_end


def _daterange(start_date: str, end_date: str):
    s = datetime.strptime(start_date, "%Y-%m-%d").date()
    e = datetime.strptime(end_date, "%Y-%m-%d").date()
    if e < s:
        raise HTTPException(400, "end_date tidak boleh lebih kecil dari start_date")
    cur = s
    while cur <= e:
        yield cur.isoformat()
        cur += timedelta(days=1)


# =========================
# REPORT: HARIAN (OWNER)
# =========================
@router.get("/daily")
def report_daily(
    date: str,
    db: DbSession = Depends(get_db),
    owner=Depends(require_roles("owner")),
):
    date = _validate_date(date)
    day_start, day_end = _day_range(date)

    sessions_row = (
        db.query(
            func.count(PlaySession.id).label("session_count"),
            func.coalesce(func.sum(PlaySession.table_cost), 0).label("table_total"),
            func.coalesce(func.sum(PlaySession.total_amount), 0).label("grand_total"),
        )
        .filter(
            PlaySession.status == "closed",
            PlaySession.start_time >= day_start,
            PlaySession.start_time < day_end,
        )
        .first()
    )

    fnb_row = (
        db.query(
            func.count(FnbOrder.id).label("fnb_order_count"),
            func.coalesce(func.sum(FnbOrder.total), 0).label("fnb_total"),
        )
        .filter(
            FnbOrder.status == "paid",
            FnbOrder.created_at >= day_start,
            FnbOrder.created_at < day_end,
        )
        .first()
    )

    return {
        "date": date,
        "sessions_closed": int(sessions_row.session_count or 0),
        "table_total": int(sessions_row.table_total or 0),
        "fnb_orders_paid": int(fnb_row.fnb_order_count or 0),
        "fnb_total": int(fnb_row.fnb_total or 0),
        "grand_total_from_sessions": int(sessions_row.grand_total or 0),
    }


# =========================
# REPORT: RANGE (OWNER)
# =========================
@router.get("/range")
def report_range(
    start_date: str,
    end_date: str,
    db: DbSession = Depends(get_db),
    owner=Depends(require_roles("owner")),
):
    start_date = _validate_date(start_date)
    end_date = _validate_date(end_date)

    days = []
    total_table = total_fnb = total_grand = 0
    total_sessions = total_fnb_orders = 0

    for d in _daterange(start_date, end_date):
        day_start, day_end = _day_range(d)

        sessions_row = (
            db.query(
                func.count(PlaySession.id).label("session_count"),
                func.coalesce(func.sum(PlaySession.table_cost), 0).label("table_total"),
                func.coalesce(func.sum(PlaySession.total_amount), 0).label("grand_total"),
            )
            .filter(
                PlaySession.status == "closed",
                PlaySession.start_time >= day_start,
                PlaySession.start_time < day_end,
            )
            .first()
        )

        fnb_row = (
            db.query(
                func.count(FnbOrder.id).label("fnb_order_count"),
                func.coalesce(func.sum(FnbOrder.total), 0).label("fnb_total"),
            )
            .filter(
                FnbOrder.status == "paid",
                FnbOrder.created_at >= day_start,
                FnbOrder.created_at < day_end,
            )
            .first()
        )

        row = {
            "date": d,
            "sessions_closed": int(sessions_row.session_count or 0),
            "table_total": int(sessions_row.table_total or 0),
            "fnb_orders_paid": int(fnb_row.fnb_order_count or 0),
            "fnb_total": int(fnb_row.fnb_total or 0),
            "grand_total_from_sessions": int(sessions_row.grand_total or 0),
        }
        days.append(row)

        total_sessions += row["sessions_closed"]
        total_table += row["table_total"]
        total_fnb_orders += row["fnb_orders_paid"]
        total_fnb += row["fnb_total"]
        total_grand += row["grand_total_from_sessions"]

    return {
        "start_date": start_date,
        "end_date": end_date,
        "summary": {
            "sessions_closed": total_sessions,
            "table_total": total_table,
            "fnb_orders_paid": total_fnb_orders,
            "fnb_total": total_fnb,
            "grand_total_from_sessions": total_grand,
        },
        "days": days,
    }


# =========================
# EXPORT: RANGE CSV (OWNER)
# =========================
@router.get("/range.csv")
def report_range_csv(
    start_date: str,
    end_date: str,
    db: DbSession = Depends(get_db),
    owner=Depends(require_roles("owner")),
):
    start_date = _validate_date(start_date)
    end_date = _validate_date(end_date)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["date", "sessions_closed", "table_total", "fnb_orders_paid", "fnb_total", "grand_total"])

    for d in _daterange(start_date, end_date):
        day_start, day_end = _day_range(d)

        sessions_row = (
            db.query(
                func.count(PlaySession.id).label("session_count"),
                func.coalesce(func.sum(PlaySession.table_cost), 0).label("table_total"),
                func.coalesce(func.sum(PlaySession.total_amount), 0).label("grand_total"),
            )
            .filter(
                PlaySession.status == "closed",
                PlaySession.start_time >= day_start,
                PlaySession.start_time < day_end,
            )
            .first()
        )

        fnb_row = (
            db.query(
                func.count(FnbOrder.id).label("fnb_order_count"),
                func.coalesce(func.sum(FnbOrder.total), 0).label("fnb_total"),
            )
            .filter(
                FnbOrder.status == "paid",
                FnbOrder.created_at >= day_start,
                FnbOrder.created_at < day_end,
            )
            .first()
        )

        writer.writerow([
            d,
            int(sessions_row.session_count or 0),
            int(sessions_row.table_total or 0),
            int(fnb_row.fnb_order_count or 0),
            int(fnb_row.fnb_total or 0),
            int(sessions_row.grand_total or 0),
        ])

    output.seek(0)
    filename = f"report_{start_date}_to_{end_date}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# =========================
# REPORT: TOP F&B ITEMS (OWNER)
# =========================
@router.get("/fnb/top-items")
def report_top_fnb_items(
    date: str,
    limit: int = 10,
    db: DbSession = Depends(get_db),
    owner=Depends(require_roles("owner")),
):
    date = _validate_date(date)
    if limit <= 0:
        limit = 10

    day_start, day_end = _day_range(date)

    rows = (
        db.query(
            FnbItem.id.label("item_id"),
            FnbItem.nama.label("nama"),
            func.coalesce(func.sum(FnbOrderItem.qty), 0).label("qty_sold"),
            func.coalesce(func.sum(FnbOrderItem.subtotal), 0).label("revenue"),
        )
        .join(FnbOrderItem, FnbOrderItem.fnb_item_id == FnbItem.id)
        .join(FnbOrder, FnbOrder.id == FnbOrderItem.fnb_order_id)
        .filter(
            FnbOrder.status == "paid",
            FnbOrder.created_at >= day_start,
            FnbOrder.created_at < day_end,
        )
        .group_by(FnbItem.id, FnbItem.nama)
        .order_by(desc(func.sum(FnbOrderItem.qty)))
        .limit(limit)
        .all()
    )

    return {
        "date": date,
        "limit": limit,
        "items": [
            {"item_id": int(r.item_id), "nama": r.nama, "qty_sold": int(r.qty_sold or 0), "revenue": int(r.revenue or 0)}
            for r in rows
        ],
    }


# =========================
# REPORT: LOW STOCK SNAPSHOT (OWNER)
# =========================
@router.get("/inventory/low-stock")
def report_low_stock(
    min: int = 5,
    db: DbSession = Depends(get_db),
    owner=Depends(require_roles("owner")),
):
    if min < 0:
        raise HTTPException(400, "min tidak boleh negatif")

    items = (
        db.query(FnbItem)
        .filter(FnbItem.is_active == 1, FnbItem.stok <= min)
        .order_by(FnbItem.stok.asc(), FnbItem.nama.asc())
        .all()
    )

    return {
        "min": min,
        "count": len(items),
        "items": [{"id": i.id, "nama": i.nama, "stok": i.stok, "harga": i.harga, "kategori": i.kategori} for i in items],
    }
