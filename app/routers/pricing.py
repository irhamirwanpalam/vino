from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DbSession

from app.database import get_db
from app.models import PricingRule, TableType
from app.auth import require_roles

router = APIRouter(prefix="/pricing", tags=["Pricing (Happy Hour)"])


@router.get("/rules")
def list_rules(db: DbSession = Depends(get_db), owner=Depends(require_roles("owner"))):
    return db.query(PricingRule).order_by(PricingRule.table_type_id.asc(), PricingRule.day_of_week.asc()).all()


@router.post("/rules")
def create_rule(payload: dict, db: DbSession = Depends(get_db), owner=Depends(require_roles("owner"))):
    """
    payload contoh:
    {
      "table_type_id": 1,
      "day_of_week": 0,
      "start_hour": 18,
      "end_hour": 23,
      "override_price_per_hour": 0,
      "multiplier_percent": 120,
      "is_active": true
    }
    """
    table_type_id = int(payload.get("table_type_id") or 0)
    day_of_week = int(payload.get("day_of_week") if payload.get("day_of_week") is not None else -1)
    start_hour = int(payload.get("start_hour") if payload.get("start_hour") is not None else -1)
    end_hour = int(payload.get("end_hour") if payload.get("end_hour") is not None else -1)
    override_price_per_hour = int(payload.get("override_price_per_hour") or 0)
    multiplier_percent = int(payload.get("multiplier_percent") or 100)
    is_active = bool(payload.get("is_active", True))

    if table_type_id <= 0:
        raise HTTPException(400, "table_type_id wajib")
    if not db.query(TableType).filter(TableType.id == table_type_id).first():
        raise HTTPException(400, "table_type_id tidak valid")

    if day_of_week < 0 or day_of_week > 6:
        raise HTTPException(400, "day_of_week harus 0..6")
    if start_hour < 0 or start_hour > 23 or end_hour < 0 or end_hour > 23:
        raise HTTPException(400, "start_hour/end_hour harus 0..23")
    if end_hour < start_hour:
        raise HTTPException(400, "end_hour tidak boleh < start_hour")

    if override_price_per_hour < 0:
        raise HTTPException(400, "override_price_per_hour tidak boleh negatif")
    if multiplier_percent <= 0:
        raise HTTPException(400, "multiplier_percent harus > 0")

    rule = PricingRule(
        table_type_id=table_type_id,
        day_of_week=day_of_week,
        start_hour=start_hour,
        end_hour=end_hour,
        override_price_per_hour=override_price_per_hour,
        multiplier_percent=multiplier_percent,
        is_active=is_active,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.patch("/rules/{rule_id}")
def update_rule(rule_id: int, payload: dict, db: DbSession = Depends(get_db), owner=Depends(require_roles("owner"))):
    rule = db.query(PricingRule).filter(PricingRule.id == rule_id).first()
    if not rule:
        raise HTTPException(404, "Rule tidak ditemukan")

    if "day_of_week" in payload:
        dow = int(payload.get("day_of_week"))
        if dow < 0 or dow > 6:
            raise HTTPException(400, "day_of_week harus 0..6")
        rule.day_of_week = dow

    if "start_hour" in payload:
        sh = int(payload.get("start_hour"))
        if sh < 0 or sh > 23:
            raise HTTPException(400, "start_hour harus 0..23")
        rule.start_hour = sh

    if "end_hour" in payload:
        eh = int(payload.get("end_hour"))
        if eh < 0 or eh > 23:
            raise HTTPException(400, "end_hour harus 0..23")
        rule.end_hour = eh

    if rule.end_hour < rule.start_hour:
        raise HTTPException(400, "end_hour tidak boleh < start_hour")

    if "override_price_per_hour" in payload:
        op = int(payload.get("override_price_per_hour") or 0)
        if op < 0:
            raise HTTPException(400, "override_price_per_hour tidak boleh negatif")
        rule.override_price_per_hour = op

    if "multiplier_percent" in payload:
        mp = int(payload.get("multiplier_percent") or 100)
        if mp <= 0:
            raise HTTPException(400, "multiplier_percent harus > 0")
        rule.multiplier_percent = mp

    if "is_active" in payload:
        rule.is_active = bool(payload.get("is_active"))

    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/rules/{rule_id}")
def delete_rule(rule_id: int, db: DbSession = Depends(get_db), owner=Depends(require_roles("owner"))):
    rule = db.query(PricingRule).filter(PricingRule.id == rule_id).first()
    if not rule:
        raise HTTPException(404, "Rule tidak ditemukan")
    db.delete(rule)
    db.commit()
    return {"message": "OK"}
