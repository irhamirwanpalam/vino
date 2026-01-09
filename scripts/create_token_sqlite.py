import sqlite3
import time
import json
import base64
import hmac
import hashlib
import os

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'billiard.db')
SECRET_KEY = "CHANGE_ME_TO_A_LONG_RANDOM_SECRET"
TOKEN_TTL_SECONDS = 60 * 60 * 24


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip('=')


def create_token(user_id: int, role: str) -> str:
    payload = {"uid": user_id, "role": role, "exp": int(time.time()) + TOKEN_TTL_SECONDS}
    payload_bytes = json.dumps(payload, separators=(",", ":")).encode()
    payload_b64 = _b64(payload_bytes)
    sig = hmac.new(SECRET_KEY.encode(), payload_b64.encode(), hashlib.sha256).digest()
    sig_b64 = _b64(sig)
    return f"{payload_b64}.{sig_b64}"


def ensure_user_and_print_token(username='kasir'):
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT, password_hash TEXT, role TEXT, is_active INTEGER, created_at DATETIME)")
        conn.commit()
        cur.execute("SELECT id, role FROM users WHERE username = ?", (username,))
        row = cur.fetchone()
        if row:
            user_id, role = row
        else:
            # simple password_hash placeholder
            ph = 'pbkdf2_sha256$dummy$dummy'
            role = 'kasir'
            cur.execute("INSERT INTO users (username, password_hash, role, is_active) VALUES (?, ?, ?, 1)", (username, ph, role))
            conn.commit()
            user_id = cur.lastrowid
        token = create_token(user_id, role)
        print(token)
    finally:
        conn.close()


if __name__ == '__main__':
    ensure_user_and_print_token()
