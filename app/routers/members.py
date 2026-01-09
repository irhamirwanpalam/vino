from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Member
from app.schemas import MemberOut, MemberCreate, MemberUpdate

router = APIRouter(prefix="/members", tags=["Members"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/", response_model=list[MemberOut])
def list_members(db: Session = Depends(get_db)):
    return db.execute(select(Member).order_by(Member.id.desc())).scalars().all()


@router.post("/", response_model=MemberOut)
def create_member(payload: MemberCreate, db: Session = Depends(get_db)):
    exists = db.execute(select(Member).where(Member.phone == payload.phone)).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="Nomor HP sudah terdaftar")

    m = Member(
        name=payload.name,
        phone=payload.phone,
        member_type=payload.member_type,
        discount_percent=payload.discount_percent,
        is_active=payload.is_active,
    )
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


@router.put("/{member_id}", response_model=MemberOut)
def update_member(member_id: int, payload: MemberUpdate, db: Session = Depends(get_db)):
    m = db.get(Member, member_id)
    if not m:
        raise HTTPException(status_code=404, detail="Member tidak ditemukan")

    if payload.phone is not None and payload.phone != m.phone:
        exists = db.execute(select(Member).where(Member.phone == payload.phone)).scalar_one_or_none()
        if exists:
            raise HTTPException(status_code=400, detail="Nomor HP sudah terdaftar")

    if payload.name is not None:
        m.name = payload.name
    if payload.phone is not None:
        m.phone = payload.phone
    if payload.member_type is not None:
        m.member_type = payload.member_type
    if payload.discount_percent is not None:
        m.discount_percent = payload.discount_percent
    if payload.is_active is not None:
        m.is_active = payload.is_active

    db.commit()
    db.refresh(m)
    return m
