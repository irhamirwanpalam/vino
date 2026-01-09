from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import SessionLocal
from app.models import BilliardTable, Session as PlaySession

router = APIRouter(prefix="/tables", tags=["Tables Status"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _calc_elapsed_remaining(s: PlaySession):
    now = datetime.now(timezone.utc)

    start = s.start_time
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)

    elapsed_minutes = int((now - start).total_seconds() // 60)
    elapsed_minutes = max(0, elapsed_minutes)

    # mode input jam
    if s.actual_hours and s.actual_hours > 0:
        total_minutes = s.actual_hours * 60
        remaining_minutes = max(0, total_minutes - elapsed_minutes)
        progress = 0 if total_minutes == 0 else round((elapsed_minutes / total_minutes) * 100, 2)
    else:
        remaining_minutes = None
        progress = None

    return elapsed_minutes, remaining_minutes, progress


@router.get("/status")
def tables_status(db: Session = Depends(get_db)):
    tables = db.execute(select(BilliardTable).order_by(BilliardTable.table_number)).scalars().all()
    open_sessions = db.execute(select(PlaySession).where(PlaySession.status == "open")).scalars().all()
    open_by_table_id = {s.table_id: s for s in open_sessions}

    result = []
    for t in tables:
        s = open_by_table_id.get(t.id)
        if not s:
            result.append({
                "table_id": t.id,
                "table_number": t.table_number,
                "table_type": {"id": t.table_type.id, "name": t.table_type.name, "price_per_hour": t.table_type.price_per_hour},
                "is_active": t.is_active,
                "is_running": False,
                "session": None,
            })
            continue

        elapsed, remaining, progress = _calc_elapsed_remaining(s)

        result.append({
            "table_id": t.id,
            "table_number": t.table_number,
            "table_type": {"id": t.table_type.id, "name": t.table_type.name, "price_per_hour": t.table_type.price_per_hour},
            "is_active": t.is_active,
            "is_running": True,
            "session": {
                "session_id": s.id,
                "start_time": s.start_time.isoformat(),
                "input_hours": s.input_hours,
                "actual_hours": s.actual_hours,
                "elapsed_minutes": elapsed,
                "remaining_minutes": remaining,
                "progress_percent": progress
            }
        })

    return result


# ✅ ENDPOINT BARU: hanya meja yang sedang berjalan
@router.get("/running")
def running_tables(db: Session = Depends(get_db)):
    q = (
        select(BilliardTable)
        .join(PlaySession, PlaySession.table_id == BilliardTable.id)
        .where(PlaySession.status == "open")
        .order_by(BilliardTable.table_number)
    )
    tables = db.execute(q).scalars().all()

    result = []
    for t in tables:
        # ambil session open untuk meja ini
        s = db.execute(
            select(PlaySession).where(PlaySession.table_id == t.id, PlaySession.status == "open")
        ).scalar_one()

        elapsed, remaining, progress = _calc_elapsed_remaining(s)

        result.append({
            "table_id": t.id,
            "table_number": t.table_number,
            "table_type": {"id": t.table_type.id, "name": t.table_type.name, "price_per_hour": t.table_type.price_per_hour},
            "session": {
                "session_id": s.id,
                "start_time": s.start_time.isoformat(),
                "input_hours": s.input_hours,
                "actual_hours": s.actual_hours,
                "elapsed_minutes": elapsed,
                "remaining_minutes": remaining,
                "progress_percent": progress
            }
        })

    return result
