from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DbSession

from app.database import get_db
from app.models import User
from app.auth import hash_password, verify_password, create_token, require_roles

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login")
def login(payload: dict, db: DbSession = Depends(get_db)):
    # payload: { "username": "kasir", "password": "123" }
    username = (payload.get("username") or "").strip()
    password = payload.get("password") or ""
    if not username or not password:
        raise HTTPException(400, "username & password wajib")

    user = db.query(User).filter(User.username == username, User.is_active == True).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(401, "Login gagal")

    token = create_token(user.id, user.role)
    return {
        "access_token": token,
        "token_type": "bearer",
        "role": user.role,
        "username": user.username,
    }


@router.post("/seed-owner")
def seed_owner(payload: dict, db: DbSession = Depends(get_db)):
    """
    Dipakai SEKALI saat setup awal.
    payload: { "username":"owner", "password":"owner123" }
    """
    username = (payload.get("username") or "").strip()
    password = payload.get("password") or ""
    if not username or not password:
        raise HTTPException(400, "username & password wajib")

    exists = db.query(User).filter(User.username == username).first()
    if exists:
        return {"message": "OK (user sudah ada)", "username": username}

    u = User(username=username, password_hash=hash_password(password), role="owner", is_active=True)
    db.add(u)
    db.commit()
    return {"message": "OK", "username": username, "role": "owner"}


@router.post("/users")
def create_user(payload: dict, db: DbSession = Depends(get_db), owner: User = Depends(require_roles("owner"))):
    # owner only
    # payload: { "username":"kasir1", "password":"123", "role":"cashier" }
    username = (payload.get("username") or "").strip()
    password = payload.get("password") or ""
    role = (payload.get("role") or "cashier").strip()

    if role not in ("cashier", "owner"):
        raise HTTPException(400, "role harus cashier/owner")
    if not username or not password:
        raise HTTPException(400, "username & password wajib")

    if db.query(User).filter(User.username == username).first():
        raise HTTPException(400, "username sudah dipakai")

    u = User(username=username, password_hash=hash_password(password), role=role, is_active=True)
    db.add(u)
    db.commit()
    return {"message": "OK", "username": username, "role": role}


@router.get("/me")
def me(user: User = Depends(require_roles("cashier", "owner"))):
    return {"id": user.id, "username": user.username, "role": user.role}
