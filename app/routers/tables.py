from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import SessionLocal
from app.models import BilliardTable, TableType
from app.schemas import TableOut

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
