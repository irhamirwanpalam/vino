from datetime import datetime
from pydantic import BaseModel, Field


class TableTypeOut(BaseModel):
    id: int
    name: str
    price_per_hour: int
    is_active: bool

    class Config:
        from_attributes = True


class TableTypeUpdate(BaseModel):
    name: str | None = None
    price_per_hour: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class TableOut(BaseModel):
    id: int
    table_number: int
    is_active: bool
    table_type: TableTypeOut

    class Config:
        from_attributes = True


class PromoOut(BaseModel):
    id: int
    name: str
    buy_hours: int
    free_hours: int
    is_active: bool

    class Config:
        from_attributes = True


class PromoCreate(BaseModel):
    name: str
    buy_hours: int = Field(ge=1)
    free_hours: int = Field(ge=0)
    is_active: bool = True


class PromoUpdate(BaseModel):
    name: str | None = None
    buy_hours: int | None = Field(default=None, ge=1)
    free_hours: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class MemberOut(BaseModel):
    id: int
    name: str
    phone: str
    member_type: str
    discount_percent: int
    is_active: bool

    class Config:
        from_attributes = True


class MemberCreate(BaseModel):
    name: str
    phone: str
    member_type: str = Field(pattern="^(REG|VIP|VVIP)$")
    discount_percent: int = Field(default=0, ge=0, le=100)
    is_active: bool = True


class MemberUpdate(BaseModel):
    name: str | None = None
    phone: str | None = None
    member_type: str | None = Field(default=None, pattern="^(REG|VIP|VVIP)$")
    discount_percent: int | None = Field(default=None, ge=0, le=100)
    is_active: bool | None = None


class ProductOut(BaseModel):
    id: int
    name: str
    price: int
    category: str
    is_active: bool

    class Config:
        from_attributes = True


class ProductCreate(BaseModel):
    name: str
    price: int = Field(ge=0)
    category: str = Field(default="GENERAL")  # DRINK/FOOD/SNACK/GENERAL
    is_active: bool = True


class ProductUpdate(BaseModel):
    name: str | None = None
    price: int | None = Field(default=None, ge=0)
    category: str | None = None
    is_active: bool | None = None


class SessionStartIn(BaseModel):
    table_number: int
    member_id: int | None = None


class SessionStartHoursIn(BaseModel):
    table_number: int
    input_hours: int = Field(ge=1)
    promo_id: int | None = None
    member_id: int | None = None


class SessionOut(BaseModel):
    id: int
    status: str
    start_time: datetime
    end_time: datetime | None

    input_hours: int
    actual_hours: int
    minutes_played: int

    member: MemberOut | None = None
    promo: PromoOut | None = None

    discount_percent: int
    discount_amount: int

    table_cost: int
    total_amount: int

    table: TableOut

    class Config:
        from_attributes = True
