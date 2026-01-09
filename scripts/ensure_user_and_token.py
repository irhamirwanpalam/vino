from app.database import SessionLocal
from app.auth import hash_password, create_token
from app.models import User


def main():
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == 'kasir').first()
        if not user:
            ph = hash_password('kasir123')
            user = User(username='kasir', password_hash=ph, role='kasir', is_active=True)
            db.add(user)
            db.commit()
            db.refresh(user)
        token = create_token(user.id, user.role)
        print(token)
    finally:
        db.close()


if __name__ == '__main__':
    main()
