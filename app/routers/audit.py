from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database import SessionLocal
from app.models import AuditLog
from app.auth import require_roles

router = APIRouter(prefix="/audit", tags=["Audit"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get('/logs')
def list_audit_logs(limit: int = 100, db: Session = Depends(get_db), owner=Depends(require_roles('owner'))):
    if limit <= 0 or limit > 1000:
        limit = 100
    rows = db.query(AuditLog).order_by(desc(AuditLog.id)).limit(limit).all()
    return [
        {
            'id': r.id,
            'actor': r.actor,
            'action': r.action,
            'object_type': r.object_type,
            'object_id': r.object_id,
            'note': r.note,
            'created_at': r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get('/logs.csv')
def audit_logs_csv(limit: int = 100, db: Session = Depends(get_db), owner=Depends(require_roles('owner'))):
    if limit <= 0 or limit > 5000:
        limit = 100
    rows = db.query(AuditLog).order_by(desc(AuditLog.id)).limit(limit).all()
    from fastapi.responses import StreamingResponse
    import io, csv

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['id','actor','action','object_type','object_id','note','created_at'])
    for r in rows:
        writer.writerow([r.id, r.actor or '', r.action or '', r.object_type or '', r.object_id or '', r.note or '', r.created_at.isoformat() if r.created_at else ''])
    output.seek(0)
    filename = f'audit_logs_{rows[0].id if rows else 0}.csv'
    return StreamingResponse(iter([output.getvalue()]), media_type='text/csv', headers={"Content-Disposition": f'attachment; filename="{filename}"'})
