from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session as DbSession

from app.database import get_db
from app.models import BrandingSetting
from app.auth import require_roles

router = APIRouter(prefix="/branding", tags=["Branding"])


@router.get("")
def get_branding(db: DbSession = Depends(get_db)):
    branding = db.query(BrandingSetting).first()
    if not branding:
        branding = BrandingSetting()
        db.add(branding)
        db.commit()
        db.refresh(branding)
    return branding


@router.put("")
def update_branding(
    payload: dict,
    db: DbSession = Depends(get_db),
    owner=Depends(require_roles("owner")),
):
    branding = db.query(BrandingSetting).first()
    if not branding:
        branding = BrandingSetting()
        db.add(branding)
        db.commit()
        db.refresh(branding)

    for field in [
        "app_name",
        "logo_url",
        "powered_by_name",
        "powered_by_logo_url",
        "show_powered_by",
    ]:
        if field in payload:
            setattr(branding, field, payload[field])

    db.commit()
    db.refresh(branding)
    return branding
