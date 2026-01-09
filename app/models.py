from datetime import datetime

from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from .database import Base


class TableType(Base):
    __tablename__ = "table_types"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    price_per_hour = Column(Integer, nullable=False)
    is_active = Column(Boolean, default=True)

    tables = relationship("BilliardTable", back_populates="table_type")


class BilliardTable(Base):
    __tablename__ = "tables"

    id = Column(Integer, primary_key=True, index=True)
    table_number = Column(Integer, unique=True, nullable=False)
    table_type_id = Column(Integer, ForeignKey("table_types.id"), nullable=False)
    is_active = Column(Boolean, default=True)

    table_type = relationship("TableType", back_populates="tables")
    sessions = relationship("Session", back_populates="table")


class Promo(Base):
    __tablename__ = "promos"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    buy_hours = Column(Integer, nullable=False)
    free_hours = Column(Integer, nullable=False)
    is_active = Column(Boolean, default=True)

    sessions = relationship("Session", back_populates="promo")


class Member(Base):
    __tablename__ = "members"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    phone = Column(String, unique=True, nullable=False)
    member_type = Column(String, nullable=False)  # REG/VIP/VVIP
    discount_percent = Column(Integer, default=0, nullable=False)
    is_active = Column(Boolean, default=True)

    sessions = relationship("Session", back_populates="member")


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    price = Column(Integer, nullable=False)
    stock = Column(Integer, nullable=False, default=0)
    category = Column(String, default="GENERAL", nullable=False)  # DRINK/FOOD/SNACK/GENERAL
    is_active = Column(Boolean, default=True)


class Session(Base):
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, index=True)
    table_id = Column(Integer, ForeignKey("tables.id"), nullable=False)

    promo_id = Column(Integer, ForeignKey("promos.id"), nullable=True)
    input_hours = Column(Integer, default=0, nullable=False)
    actual_hours = Column(Integer, default=0, nullable=False)

    member_id = Column(Integer, ForeignKey("members.id"), nullable=True)
    discount_percent = Column(Integer, default=0, nullable=False)
    discount_amount = Column(Integer, default=0, nullable=False)

    start_time = Column(DateTime, default=datetime.utcnow, nullable=False)
    end_time = Column(DateTime, nullable=True)

    status = Column(String, default="open", nullable=False)  # open/closed

    minutes_played = Column(Integer, default=0, nullable=False)

    table_cost = Column(Integer, default=0, nullable=False)
    total_amount = Column(Integer, default=0, nullable=False)
    payment_method = Column(String, default="unpaid", nullable=False)  # unpaid/cash/transfer/qris
    payment_status = Column(String, default="unpaid", nullable=False)  # unpaid/paid
    paid_at = Column(DateTime, nullable=True)

    table = relationship("BilliardTable", back_populates="sessions")
    promo = relationship("Promo", back_populates="sessions")
    member = relationship("Member", back_populates="sessions")


# =========================
# F&B MODELS
# =========================

class FnbItem(Base):
    __tablename__ = "fnb_items"

    id = Column(Integer, primary_key=True, index=True)
    nama = Column(String(100), nullable=False)
    harga = Column(Integer, nullable=False, default=0)
    stok = Column(Integer, nullable=False, default=0)
    kategori = Column(String(50), nullable=True)
    is_active = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FnbOrder(Base):
    __tablename__ = "fnb_orders"

    id = Column(Integer, primary_key=True, index=True)
    billing_id = Column(Integer, ForeignKey("sessions.id"), nullable=False, index=True)

    total = Column(Integer, nullable=False, default=0)
    status = Column(String(20), nullable=False, default="open")  # open/paid/cancelled
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    items = relationship("FnbOrderItem", back_populates="order", cascade="all, delete-orphan")


class FnbOrderItem(Base):
    __tablename__ = "fnb_order_items"

    id = Column(Integer, primary_key=True, index=True)
    fnb_order_id = Column(Integer, ForeignKey("fnb_orders.id"), nullable=False, index=True)
    fnb_item_id = Column(Integer, ForeignKey("fnb_items.id"), nullable=False, index=True)

    qty = Column(Integer, nullable=False, default=1)
    harga = Column(Integer, nullable=False, default=0)
    subtotal = Column(Integer, nullable=False, default=0)

    order = relationship("FnbOrder", back_populates="items")
# =========================
# ORDER MODELS (UNTUK ROUTER orders.py)
# =========================

class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False, index=True)

    total = Column(Integer, default=0, nullable=False)
    status = Column(String, default="open", nullable=False)  # open/paid/cancelled
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)

    qty = Column(Integer, default=1, nullable=False)
    price = Column(Integer, default=0, nullable=False)
    subtotal = Column(Integer, default=0, nullable=False)

    order = relationship("Order", back_populates="items")
    product = relationship("Product")
# =========================
# F&B STOCK LOGS (INVENTORY HISTORY)
# =========================

class FnbStockLog(Base):
    __tablename__ = "fnb_stock_logs"

    id = Column(Integer, primary_key=True, index=True)
    fnb_item_id = Column(Integer, ForeignKey("fnb_items.id"), nullable=False, index=True)

    # qty: + untuk restock/return, - untuk sale/adjust
    qty = Column(Integer, nullable=False, default=0)

    # RESTOCK / SALE / RETURN / ADJUST
    action = Column(String(20), nullable=False, default="RESTOCK")

    note = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    item = relationship("FnbItem")


# Product stock logs (inventory history for `products`)
class ProductStockLog(Base):
    __tablename__ = "product_stock_logs"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)

    qty = Column(Integer, nullable=False, default=0)
    action = Column(String(20), nullable=False, default="RESTOCK")
    note = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    product = relationship("Product")
# =========================
# AUDIT LOGS
# =========================

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor = Column(String(100), nullable=True)  # username or system
    action = Column(String(100), nullable=False)  # e.g., CLOSE_SESSION, PAY_SESSION, LOCK_ORDER
    object_type = Column(String(50), nullable=True)
    object_id = Column(Integer, nullable=True)
    note = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # optional relationship helpers omitted to keep decoupling
# =========================
# USERS (AUTH)
# =========================

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="cashier")  # cashier / owner
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
# =========================
# HAPPY HOUR PRICING RULES
# =========================

class PricingRule(Base):
    __tablename__ = "pricing_rules"

    id = Column(Integer, primary_key=True, index=True)
    table_type_id = Column(Integer, ForeignKey("table_types.id"), nullable=False, index=True)

    # 0=Monday ... 6=Sunday
    day_of_week = Column(Integer, nullable=False, default=0)

    # jam dalam format 0-23
    start_hour = Column(Integer, nullable=False, default=0)
    end_hour = Column(Integer, nullable=False, default=23)

    # jika diisi > 0, override harga/jam
    override_price_per_hour = Column(Integer, nullable=False, default=0)

    # jika override=0, bisa pakai multiplier (mis. 120 berarti 120% dari base)
    multiplier_percent = Column(Integer, nullable=False, default=100)

    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    table_type = relationship("TableType")
# =========================
# BRANDING SETTINGS
# =========================
class BrandingSetting(Base):
    __tablename__ = "branding_settings"

    id = Column(Integer, primary_key=True, index=True)

    app_name = Column(String(100), nullable=False, default="Billing Billiard")
    logo_url = Column(String(255), nullable=True)

    powered_by_name = Column(String(100), nullable=False, default="Powered by YourBrand")
    powered_by_logo_url = Column(String(255), nullable=True)
    show_powered_by = Column(Boolean, default=True)

    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
# =========================
# PRINTER SETTINGS
# =========================
class PrinterSetting(Base):
    __tablename__ = "printer_settings"

    id = Column(Integer, primary_key=True, index=True)

    paper_width_mm = Column(Integer, default=80)  # 80 atau 58
    font_scale = Column(Integer, default=100)     # 100 = normal, 110 = besar
    show_logo = Column(Boolean, default=True)
    auto_print = Column(Boolean, default=False)

    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
