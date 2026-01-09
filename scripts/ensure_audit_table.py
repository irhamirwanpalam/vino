# Script: ensure_audit_table.py
# Tujuan: pastikan tabel audit_logs ada dengan memanggil metadata.create_all

from app.database import engine
from app.models import Base

if __name__ == '__main__':
    print('Running Base.metadata.create_all(bind=engine) ...')
    Base.metadata.create_all(bind=engine)
    print('Done. All tables ensured.')
