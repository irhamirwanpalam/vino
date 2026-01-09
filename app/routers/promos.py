from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Promo
from app.schemas import PromoOut, PromoCreate, PromoUpdate

router = APIRouter(prefix="/promos", tags=["Promos"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/", response_model=list[PromoOut])
def list_promos(db: Session = Depends(get_db)):
    return db.execute(select(Promo).order_by(Promo.id)).scalars().all()


@router.post("/", response_model=PromoOut)
def create_promo(payload: PromoCreate, db: Session = Depends(get_db)):
    exists = db.execute(select(Promo).where(Promo.name == payload.name)).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="Nama promo sudah ada")

    p = Promo(
        name=payload.name,
        buy_hours=payload.buy_hours,
        free_hours=payload.free_hours,
        is_active=payload.is_active,
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@router.put("/{promo_id}", response_model=PromoOut)
def update_promo(promo_id: int, payload: PromoUpdate, db: Session = Depends(get_db)):
    p = db.get(Promo, promo_id)
    if not p:
        raise HTTPException(status_code=404, detail="Promo tidak ditemukan")

    if payload.name is not None:
        p.name = payload.name
    if payload.buy_hours is not None:
        p.buy_hours = payload.buy_hours
    if payload.free_hours is not None:
        p.free_hours = payload.free_hours
    if payload.is_active is not None:
        p.is_active = payload.is_active

    db.commit()
    db.refresh(p)
    return p
