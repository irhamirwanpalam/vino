from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session as DbSession

from app.database import get_db
from app.models import PrinterSetting
from app.auth import require_roles

router = APIRouter(prefix="/printer", tags=["Printer Settings"])


@router.get("")
def get_printer_setting(db: DbSession = Depends(get_db)):
    setting = db.query(PrinterSetting).first()
    if not setting:
        setting = PrinterSetting()
        db.add(setting)
        db.commit()
        db.refresh(setting)
    return setting


@router.put("")
def update_printer_setting(
    payload: dict,
    db: DbSession = Depends(get_db),
    owner=Depends(require_roles("owner")),
):
    setting = db.query(PrinterSetting).first()
    if not setting:
        setting = PrinterSetting()
        db.add(setting)
        db.commit()
        db.refresh(setting)

    for field in [
        "paper_width_mm",
        "font_scale",
        "show_logo",
        "auto_print",
    ]:
        if field in payload:
            setattr(setting, field, payload[field])

    db.commit()
    db.refresh(setting)
    return setting
