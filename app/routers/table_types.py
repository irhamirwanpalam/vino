from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import SessionLocal
from app.models import TableType
from app.schemas import TableTypeOut, TableTypeUpdate

router = APIRouter(prefix="/table-types", tags=["Table Types"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/", response_model=list[TableTypeOut])
def get_table_types(db: Session = Depends(get_db)):
    return db.execute(select(TableType)).scalars().all()


@router.put("/{table_type_id}", response_model=TableTypeOut)
def update_table_type(table_type_id: int, payload: TableTypeUpdate, db: Session = Depends(get_db)):
    table_type = db.get(TableType, table_type_id)
    if not table_type:
        raise HTTPException(status_code=404, detail="Table type tidak ditemukan")

    if payload.name is not None:
        table_type.name = payload.name
    if payload.price_per_hour is not None:
        table_type.price_per_hour = payload.price_per_hour
    if payload.is_active is not None:
        table_type.is_active = payload.is_active

    db.commit()
    db.refresh(table_type)
    return table_type
