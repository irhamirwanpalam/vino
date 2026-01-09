from __future__ import annotations

from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session as DbSession

from app.database import get_db
from app.models import Session as PlaySession, BilliardTable, TableType, FnbOrder, Order

router = APIRouter(prefix="/invoice", tags=["Invoice"])


def rupiah(n) -> str:
  try:
    n = int(round(n or 0))
  except Exception:
    n = 0
  # format 1.234.567
  s = f"{n:,}".replace(",", ".")
  # use non-breaking space after Rp to keep currency with number on narrow receipts
  return "Rp\u00A0" + s


def fmt_dt(dt) -> str:
    if not dt:
        return "-"
    if isinstance(dt, str):
        # best effort
        try:
            dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        except Exception:
            return dt
    try:
        return dt.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(dt)


@router.get("/{session_id}", response_class=HTMLResponse)
def invoice_html(session_id: int, format: str | None = None, db: DbSession = Depends(get_db)):
    # Session
    sess = db.query(PlaySession).filter(PlaySession.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    # Table info
    meja_no = getattr(sess, "table_id", None)
    table_type_name = "-"

    if getattr(sess, "table", None) is not None:
        # relationship exists
        meja_no = getattr(sess.table, "table_number", meja_no)
        if getattr(sess.table, "table_type", None) is not None:
            table_type_name = getattr(sess.table.table_type, "name", "-")
    else:
        # fallback manual join
        t = None
        if getattr(sess, "table_id", None) is not None:
            t = db.query(BilliardTable).filter(BilliardTable.id == sess.table_id).first()
        if t:
            meja_no = getattr(t, "table_number", meja_no)
            tt = None
            if getattr(t, "table_type_id", None) is not None:
                tt = db.query(TableType).filter(TableType.id == t.table_type_id).first()
            if tt:
                table_type_name = getattr(tt, "name", "-")

    # Totals (match your DB schema from seed.py)
    meja_total = getattr(sess, "table_cost", 0) or 0

    # F&B total: if there is an order linked to this billing/session
    fnb_total = 0
    order = db.query(FnbOrder).filter(FnbOrder.billing_id == sess.id).order_by(FnbOrder.id.desc()).first()
    if order:
      # prefer `total` (current schema), but fall back to `total_amount` for legacy variations
      fnb_total = getattr(order, "total", None)
      if fnb_total is None:
        fnb_total = getattr(order, "total_amount", None)
      # if still missing, sum item subtotals
      if fnb_total is None:
        try:
          fnb_total = sum((getattr(it, "subtotal", 0) or 0) for it in getattr(order, "items", []) )
        except Exception:
          fnb_total = 0
      fnb_total = int(fnb_total or 0)

    # Legacy Order totals (some routes use `Order` / `order_items`) - include these too
    orders_total = 0
    try:
      legacy_orders = db.query(Order).filter(Order.session_id == sess.id).all()
      orders_total = sum((getattr(o, "total", 0) or 0) for o in legacy_orders)
    except Exception:
      orders_total = 0

    # Compute grand total as meja + fnb (menu) + legacy orders
    # Note: some sessions may have `total_amount` set only to meja; to ensure invoice
    # shows all items we compute the sum here.
    grand_total = int((meja_total or 0) + (fnb_total or 0) + (orders_total or 0))

    status = (getattr(sess, "status", "-") or "-").upper()
    mulai = getattr(sess, "start_time", None)
    selesai = getattr(sess, "end_time", None)

    # For cashier usage we always render the receipt (POS) layout.
    # Ignore `format` param and prefer receipt-style output.
    fmt = 'receipt'

    # Prepare optional F&B rows: hide rows that are zero to avoid confusion
    fnb_menu_row = f"<div>F&amp;B (Menu)</div><div class='v'>{rupiah(fnb_total)}</div>" if (fnb_total or 0) > 0 else ""
    fnb_orders_row = f"<div>F&amp;B (Orders)</div><div class='v'>{rupiah(orders_total)}</div>" if (orders_total or 0) > 0 else ""

    # Prepare detailed item lists (HTML) for FNB menu and legacy orders
    fnb_items_html = ""
    try:
      if order:
        rows = []
        for it in getattr(order, 'items', []) or []:
          # resolve name (try relation then DB lookup)
          name = getattr(it, 'fnb_item_id', None)
          try:
            from app.models import FnbItem
            fi = db.query(FnbItem).filter(FnbItem.id == it.fnb_item_id).first()
            if fi:
              name = getattr(fi, 'nama', name)
          except Exception:
            pass

          qty = getattr(it, 'qty', 0) or 0
          harga = getattr(it, 'harga', 0) or 0
          subtotal_it = getattr(it, 'subtotal', harga * qty) or 0
          rows.append(f"<tr><td class='name'>{name}</td><td class='qty'>{qty}</td><td class='price'>{rupiah(harga)}</td><td class='sub'>{rupiah(subtotal_it)}</td></tr>")

        if rows:
          header = "<thead><tr><td class='name'>Nama</td><td class='qty'>Qty</td><td class='price'>Harga</td><td class='sub'>Subtotal</td></tr></thead>"
          fnb_items_html = "<div style='margin-top:10px'><strong>Detail F&B (Menu)</strong><table class='items-table'>" + header + "<tbody>" + "".join(rows) + "</tbody></table></div>"
    except Exception:
      fnb_items_html = ""

    legacy_items_html = ""
    try:
      from app.models import OrderItem, Product
      legacy_orders = db.query(Order).filter(Order.session_id == sess.id).all()
      rows2 = []
      for o in legacy_orders or []:
        for it in getattr(o, 'items', []) or []:
          prod = db.get(Product, getattr(it, 'product_id', None))
          pname = getattr(prod, 'name', None) or getattr(it, 'product_id', None)
          qty = getattr(it, 'qty', 0) or 0
          price = getattr(it, 'price', 0) or 0
          subtotal_it = getattr(it, 'subtotal', price * qty) or 0
          rows2.append(f"<tr><td class='name'>{pname}</td><td class='qty'>{qty}</td><td class='price'>{rupiah(price)}</td><td class='sub'>{rupiah(subtotal_it)}</td></tr>")

      if rows2:
        header2 = "<thead><tr><td class='name'>Nama</td><td class='qty'>Qty</td><td class='price'>Harga</td><td class='sub'>Subtotal</td></tr></thead>"
        legacy_items_html = "<div style='margin-top:10px'><strong>Detail F&B (Orders)</strong><table class='items-table'>" + header2 + "<tbody>" + "".join(rows2) + "</tbody></table></div>"
    except Exception:
      legacy_items_html = ""

    html_template = """<!doctype html>
<html lang='id'>
<head>
  <meta charset='utf-8'/>
  <meta name='viewport' content='width=device-width, initial-scale=1'/>
  <title>Invoice #{{SESSID}}</title>
  <style>
    :root {
      /* default on-screen paper width for cashier UI (approx 320px)
         print media will override to 80mm for thermal printers */
      --paper-w: 320px;
      --paper-radius: 14px;
      --ink: #111827;
      --muted: #6b7280;
      --line: #e5e7eb;
    }
    body {
      margin: 0;
      font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial;
      color: var(--ink);
      background: transparent;
    }
    .paper {
      width: min(92vw, var(--paper-w));
      margin: 0 auto;
      background: #fff;
      border-radius: var(--paper-radius);
      box-shadow: 0 8px 20px rgba(0,0,0,.06);
      padding: 14px 14px;
      box-sizing: border-box;
      color: var(--ink);
    }
    .brand {
      text-align: center;
      margin-bottom: 12px;
    }
    .brand h1 {
      margin: 0;
      font-size: 22px;
      letter-spacing: .3px;
    }
    .brand .sub {
      margin-top: 2px;
      color: var(--muted);
    }
    .pill {
      display: inline-block;
      margin-top: 10px;
      padding: 6px 12px;
      border: 1px solid var(--line);
      border-radius: 999px;
      font-size: 12px;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: .12em;
    }
    .rule {
      border-top: 1px dashed #e5e7eb;
      margin: 12px 0;
    }
    /* Item table layout --- makes columns align on narrow receipts */
    .items-table { width:100%; border-collapse: collapse; margin-top:6px; font-size:13px; }
    .items-table td { padding: 4px 0; vertical-align: top; }
    /* name column: allow ellipsis for very long names on thermal receipts */
    .items-table td.name { width: 56%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    /* numeric columns: keep nowrap and align right */
    .items-table td.qty { width: 10%; text-align:center; white-space: nowrap; }
    .items-table td.price, .items-table td.sub { width: 17%; text-align:right; white-space: nowrap; }
    .items-table thead td { font-weight:700; padding-bottom:6px }
    .grid {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 6px 8px;
      font-size: 13px;
      align-items: center;
    }
    .k { color: var(--muted); }
    .v { text-align: right; font-weight: 600; }

    .totals {
      margin-top: 10px;
      padding-top: 10px;
      border-top: 1px dashed #cbd5e1;
    }
    .grand {
      display: grid;
      grid-template-columns: 1fr auto;
      align-items: baseline;
      margin-top: 10px;
      padding-top: 10px;
      border-top: 1px solid var(--line);
    }
    .grand .label {
      font-size: 16px;
      font-weight: 800;
      letter-spacing: .3px;
    }
    .grand .value {
      font-size: 22px;
      font-weight: 900;
      color: #0b1220;
    }

    .powered {
      margin-top: 18px;
      text-align: center;
      color: var(--muted);
      line-height: 1.35;
    }
    .powered .p1 { font-style: italic; }
    .powered .p2 { font-style: italic; font-weight: 800; color: #111827; }

    /* =====================
       PRINT (POS-80 / A4)
       =====================
       Chrome kadang mengabaikan lebar container kalau tidak di-set via @page + html/body.
       Ini bikin preview POS-80 jadi "kecil banget"/mepet kiri atau bahkan terlihat kosong.
    */
    /* Jangan paksa size di @page supaya masih aman kalau user print ke A4.
       Lebar 80mm kita kontrol lewat .paper + html/body di @media print. */
    @page { margin: 0; }
    @media print {
      html, body {
        width: 100%;
        margin: 0;
        padding: 0;
        background: #fff;
        -webkit-print-color-adjust: exact;
        print-color-adjust: exact;
      }
      /* Pastikan hanya struk yang tercetak */
      body > *:not(.paper) { display: none !important; }

      .paper {
        width: 80mm;
        margin: 0 auto;
        padding: 6mm 5mm;
        box-shadow: none;
        border-radius: 0;
      }

      /* Typography lebih pas untuk thermal */
      .brand h1 { font-size: 14px; margin-bottom:2px }
      .meta td { font-size: 11px; padding: 3px 0; }
      .totals td { font-size: 12px; padding: 3px 0; }
      .grand td { font-size: 14px; }
      .powered { margin-top: 8px; }
      /* Make table more compact for 80/58mm thermal printers */
      .items-table { font-size: 11px; }
      .items-table td { padding: 2px 0; }
      /* More aggressive max-width for name column to fit 58mm rolls. Keep ellipsis. */
      .items-table td.name { max-width: 36mm; display: inline-block; vertical-align: top; }
      /* Reduce brand size on thermal */
      .brand h1 { font-size: 13px; }
    }
  </style>
</head>
<body>
  <div class='paper'>
    <div class='brand'>
      <h1>Billiard Pro System</h1>
      <div class='sub'>Invoice / Struk</div>
      <div class='pill'>{{STATUS}}</div>
    </div>

    <div class='rule'></div>

    <div class='grid'>
      <div class='k'>Session ID</div><div class='v'>#{{SESSID}}</div>
      <div class='k'>Meja</div><div class='v'>{{MEJA_NO}}</div>
      <div class='k'>Tipe</div><div class='v'>{{TABLE_TYPE}}</div>
      <div class='k'>Mulai</div><div class='v'>{{MULAI}}</div>
      <div class='k'>Selesai</div><div class='v'>{{SELESAI}}</div>
    </div>

    <div class='rule'></div>

    <div class='grid'>
      <div>Meja</div><div class='v'>{{MEJA_TOTAL}}</div>
      <div>Diskon</div><div class='v'>- {{DISCOUNT}}</div>
      <div class='k'>Subtotal Meja</div><div class='v'>{{MEJA_TOTAL}}</div>
      {{FNB_MENU_ROW}}
      {{FNB_ORDERS_ROW}}
    </div>

    {{FNB_ITEMS}}
    {{LEGACY_ITEMS}}

    <div class='grand'>
      <div class='label'>GRAND TOTAL</div>
      <div class='value'>{{GRAND_TOTAL}}</div>
    </div>

    <div class='powered'>
      <div class='p1'>Powered by</div>
      <div class='p2'>PutraPradipta</div>
      <div style='margin-top:10px'>Terima kasih 🙏</div>
    </div>
  </div>
</body>
</html>"""

    # Fill placeholders safely
    html = html_template.replace('{{STATUS}}', str(status))
    html = html.replace('{{SESSID}}', str(sess.id))
    html = html.replace('{{MEJA_NO}}', str(meja_no if meja_no is not None else '-'))
    html = html.replace('{{TABLE_TYPE}}', str(table_type_name))
    html = html.replace('{{MULAI}}', fmt_dt(mulai))
    html = html.replace('{{SELESAI}}', fmt_dt(selesai))
    html = html.replace('{{MEJA_TOTAL}}', rupiah(meja_total))
    html = html.replace('{{DISCOUNT}}', rupiah(0))
    html = html.replace('{{FNB_MENU_ROW}}', fnb_menu_row)
    html = html.replace('{{FNB_ORDERS_ROW}}', fnb_orders_row)
    html = html.replace('{{FNB_ITEMS}}', fnb_items_html)
    html = html.replace('{{LEGACY_ITEMS}}', legacy_items_html)
    html = html.replace('{{GRAND_TOTAL}}', rupiah(grand_total))

    return HTMLResponse(content=html)
