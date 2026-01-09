from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import SessionLocal
from app.models import BilliardTable, TableType
from app.schemas import TableOut
from app.auth import require_roles
from fastapi import Body

router = APIRouter(prefix="/tables", tags=["Tables"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/", response_model=list[TableOut])
def list_tables(db: Session = Depends(get_db)):
    # join otomatis via relationship ketika di-serialize
    return db.execute(select(BilliardTable).order_by(BilliardTable.table_number)).scalars().all()


@router.get("/status")
def tables_status(db: Session = Depends(get_db)):
    # return simplified status for UI/tests: table_number, is_active, is_running, id
    rows = db.execute(select(BilliardTable).order_by(BilliardTable.table_number)).scalars().all()
    out = []
    from app.models import Session as PlaySession
    for r in rows:
        running = db.query(PlaySession).filter(PlaySession.table_id == r.id, PlaySession.status == 'open').first() is not None
        out.append({
            'id': r.id,
            'table_number': r.table_number,
            'is_active': bool(r.is_active),
            'is_running': bool(running),
            'table_type': getattr(r.table_type, 'name', None) if getattr(r, 'table_type', None) else None,
        })
    return out



@router.put("/{table_id}", response_model=TableOut)
def update_table(table_id: int, table_type_id: int | None = None, is_active: bool | None = None, db: Session = Depends(get_db)):
    table = db.get(BilliardTable, table_id)
    if not table:
        raise HTTPException(status_code=404, detail="Meja tidak ditemukan")

    if table_type_id is not None:
        tt = db.get(TableType, table_type_id)
        if not tt:
            raise HTTPException(status_code=404, detail="Table type tidak ditemukan")
        table.table_type_id = table_type_id

    if is_active is not None:
        table.is_active = is_active

    db.commit()
    db.refresh(table)
    return table


@router.post("/init-default-25")
def init_default_25(db: Session = Depends(get_db), owner=Depends(require_roles("owner"))):
    """Create 25 default table slots if they don't exist. Owner only."""
    # ensure we have table types
    tt_7 = db.query(TableType).filter(TableType.name == '7feet').first()
    tt_9 = db.query(TableType).filter(TableType.name == '9feet').first()
    if not tt_7 or not tt_9:
        raise HTTPException(status_code=400, detail='Table types 7feet/9feet must exist')

    created = []
    for n in range(1, 26):
        existing = db.query(BilliardTable).filter(BilliardTable.table_number == n).first()
        if not existing:
            default_type_id = tt_9.id if n <= 15 else tt_7.id
            t = BilliardTable(table_number=n, table_type_id=default_type_id, is_active=True)
            db.add(t)
            created.append(n)

    db.commit()
    return {"message": "OK", "created_table_numbers": created}


@router.patch("/toggle/{table_id}")
def toggle_table_active(table_id: int, payload: dict = Body(...), db: Session = Depends(get_db), owner=Depends(require_roles("owner"))):
    t = db.get(BilliardTable, table_id)
    if not t:
        raise HTTPException(status_code=404, detail="Meja tidak ditemukan")
    if 'is_active' not in payload:
        raise HTTPException(status_code=400, detail="is_active field required")
    t.is_active = bool(payload.get('is_active'))
    db.commit()
    db.refresh(t)
    return t
