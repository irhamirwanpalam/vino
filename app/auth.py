import base64
import hashlib
import hmac
import json
import time
from typing import Optional

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session as DbSession

from app.database import get_db
from app.models import User
from app.config import SECRET_KEY, TOKEN_TTL_SECONDS

bearer = HTTPBearer(auto_error=False, scheme_name="BearerAuth")


# =========================
# PASSWORD HASH
# =========================
def hash_password(password: str, salt: Optional[str] = None) -> str:
    if salt is None:
        salt = base64.urlsafe_b64encode(hashlib.sha256(str(time.time()).encode()).digest())[:16].decode()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000)
    return f"pbkdf2_sha256${salt}${base64.urlsafe_b64encode(dk).decode()}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algo, salt, hashed = password_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000)
        return hmac.compare_digest(base64.urlsafe_b64encode(dk).decode(), hashed)
    except Exception:
        return False


# =========================
# TOKEN (HMAC SIGNED)
# =========================
def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def create_token(user_id: int, role: str) -> str:
    payload = {
        "uid": user_id,
        "role": role,
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    payload_bytes = json.dumps(payload, separators=(",", ":")).encode()
    payload_b64 = _b64(payload_bytes)
    sig = hmac.new(SECRET_KEY.encode(), payload_b64.encode(), hashlib.sha256).digest()
    sig_b64 = _b64(sig)
    return f"{payload_b64}.{sig_b64}"


def decode_token(token: str) -> dict:
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(SECRET_KEY.encode(), payload_b64.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(_b64(expected_sig), sig_b64):
            raise HTTPException(401, "Token tidak valid")

        payload = json.loads(_unb64(payload_b64).decode())
        if int(payload.get("exp", 0)) < int(time.time()):
            raise HTTPException(401, "Token expired")
        return payload
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(401, "Token tidak valid")


# =========================
# DEPENDENCIES
# =========================
def get_current_user(
    cred: HTTPAuthorizationCredentials = Depends(bearer),
    db: DbSession = Depends(get_db),
) -> User:
    if not cred or cred.scheme.lower() != "bearer":
        raise HTTPException(401, "Butuh Authorization: Bearer <token>")

    data = decode_token(cred.credentials)
    user = db.query(User).filter(User.id == int(data["uid"]), User.is_active == True).first()
    if not user:
        raise HTTPException(401, "User tidak valid")
    return user


def require_roles(*roles: str):
    # normalize roles so older scripts using Indonesian names (e.g. 'kasir') remain compatible
    def _normalize(r: str) -> str:
        if r is None:
            return r
        r = r.strip().lower()
        if r == 'kasir':
            return 'cashier'
        return r

    normalized_allowed = { _normalize(r) for r in roles }

    def _dep(user: User = Depends(get_current_user)) -> User:
        user_role = _normalize(getattr(user, 'role', None))
        if user_role not in normalized_allowed:
            raise HTTPException(403, "Akses ditolak")
        return user
    return _dep
