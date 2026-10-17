"""WorkDesk EER diyagramını HTML/SVG olarak üretir.

Kullanım:
    python3 docs/diagram/build_eer.py
Çıktı: docs/diagram/eer.html (PNG'ye headless Chrome ile çevrilir, bkz. docs/eer.png)

Gösterim (Elmasri-Navathe EER, kısaltılmış):
  - Kutu: varlık; çift çerçeve: zayıf varlık; altı çizili nitelik: anahtar;
    kesikli/italik nitelik: türetilmiş nitelik.
  - Çizgi: ilişki; ortadaki etiket ilişki adı; uçlardaki 1 / N / M: kardinalite.
  - Kalın çizgi yarısı: o varlığın katılımı total; ince yarısı: partial.
  - Elmas: M:N veya ternary ilişki (niteliklerle). Daire (d): disjoint specialization.
"""
from html import escape
from pathlib import Path
import math

W = 250          # kutu genişliği
LH = 18          # nitelik satır yüksekliği
HEAD = 30


def X(c):
    return c


def Y(r):
    return r


# ad: (kolon, satır, başlık, tür, [nitelikler])
# nitelik öneki: '_' anahtar, '~' türetilmiş
E = {
    # Organizasyon
    "dept": (1100, 1600, "Department", "strong", ["_dept_id", "name"]),
    "job": (700, 1900, "JobTitle", "strong", ["_job_title_id", "name", "level"]),
    "emp": (1545, 1450, "Employee", "strong", [
        "_employee_id", "name (first_name, last_name)", "email", "phone", "hire_date",
        "employment_type", "is_active", "UserAccount: username, password_hash"]),
    "role": (2450, 1300, "AppRole", "strong", ["_role_id", "code"]),
    "proj": (1545, 1880, "Project", "strong", ["_project_id", "code", "name", "start_date", "end_date", "status"]),
    # Talepler
    "req": (1545, 1020, "Request", "strong", [
        "_request_id", "request_type", "title", "description", "priority", "status",
        "created_at", "updated_at", "closed_at"]),
    "leave": (1330, 700, "LeaveRequest", "sub", ["start_date", "end_date", "day_count", "balance_applied"]),
    "exp": (900, 700, "ExpenseRequest", "sub", ["business_purpose", "trip_start", "trip_end", "~total_amount_try"]),
    "veh": (1760, 700, "VehicleRequest", "sub", ["start_at", "end_at", "destination", "purpose", "is_active"]),
    "sw": (2190, 700, "SoftwareRequest", "sub", ["seat_count", "duration_months", "justification"]),
    "item": (900, 330, "ExpenseItem", "weak", [
        "_item_no (kısmi)", "spent_on", "merchant", "amount", "description", "~amount_try"]),
    "step": (2000, 1060, "ApprovalStep", "weak", [
        "_step_no (kısmi)", "status", "activated_at", "decided_at", "comment"]),
    "rule": (2450, 1000, "ApprovalRule", "strong", ["_rule_id", "request_type", "step_no", "approver_kind", "min_amount"]),
    "deleg": (2000, 1300, "ApprovalDelegation", "strong", [
        "_delegation_id", "start_date", "end_date", "request_type (NULL=tümü)", "reason"]),
    # Kaynaklar
    "ltype": (1330, 330, "LeaveType", "strong", ["_leave_type_id", "name", "annual_quota", "is_paid"]),
    "lbal": (550, 1550, "LeaveBalance", "strong", ["_year", "entitled_days", "used_days", "~remaining_days"]),
    "cat": (900, 60, "ExpenseCategory", "strong", ["_category_id", "name", "max_per_item"]),
    "cur": (600, 60, "Currency", "strong", ["_currency_code", "name", "symbol"]),
    "rate": (200, 60, "ExchangeRate", "weak", ["_rate_date (kısmi)", "rate_to_try"]),
    "pay": (550, 1250, "ReimbursementPayment", "strong", ["_payment_id", "amount_try", "paid_at", "bank_ref"]),
    "vhc": (1760, 330, "Vehicle", "strong", ["_vehicle_id", "plate", "brand", "model", "seats", "status"]),
    "prod": (2190, 330, "SoftwareProduct", "strong", ["_product_id", "vendor", "name", "license_model", "monthly_cost"]),
    "lic": (2750, 330, "SoftwareLicense", "strong", ["_license_id", "start_date", "end_date", "unit_monthly_cost"]),
    # AI
    "rfile": (550, 330, "ReceiptFile", "strong", ["_file_id", "storage_path", "mime_type", "size_bytes", "sha256 (UQ)"]),
    "rchk": (200, 330, "ReceiptAICheck", "strong", [
        "_check_id", "model_name", "extracted_* (tutar, tarih, işletme)", "decision", "confidence", "reason"]),
    "pdoc": (2650, 1650, "PolicyDocument", "strong", ["_doc_id", "title", "category", "version", "is_active"]),
    "pchk": (2650, 1950, "PolicyChunk", "weak", ["_chunk_no (kısmi)", "content", "embedding"]),
    "csess": (2000, 1700, "ChatSession", "strong", ["_session_id", "started_at", "last_message_at"]),
    "cmsg": (2300, 1900, "ChatMessage", "strong", ["_message_id", "sender", "content", "intent", "latency_ms"]),
    # Yemekhane
    "caf": (100, 2250, "Cafeteria", "strong", ["_cafeteria_id", "name", "location"]),
    "menu": (500, 2250, "DailyMenu", "strong", ["_menu_id", "menu_date", "meal_period"]),
    "dish": (950, 2250, "Dish", "strong", ["_dish_id", "name", "category", "calories", "is_vegetarian"]),
    "alg": (1350, 2250, "Allergen", "strong", ["_allergen_id", "name"]),
    # İzlenebilirlik
    "notif": (1100, 1020, "Notification", "strong", ["_notification_id", "message", "is_read", "created_at"]),
    "audit": (2000, 2000, "AuditLog", "strong", ["_log_id", "entity_name", "entity_id", "action", "old_value", "new_value"]),
}

GROUP_COLOR = {
    "dept": "#2563eb", "job": "#2563eb", "emp": "#2563eb", "role": "#2563eb", "proj": "#2563eb",
    "req": "#7c3aed", "leave": "#7c3aed", "exp": "#7c3aed", "veh": "#7c3aed", "sw": "#7c3aed",
    "item": "#7c3aed", "step": "#7c3aed", "rule": "#7c3aed", "deleg": "#7c3aed",
    "ltype": "#0d9488", "lbal": "#0d9488", "cat": "#0d9488", "cur": "#0d9488", "rate": "#0d9488",
    "pay": "#0d9488", "vhc": "#0d9488", "prod": "#0d9488", "lic": "#0d9488",
    "rfile": "#db2777", "rchk": "#db2777", "pdoc": "#db2777", "pchk": "#db2777", "csess": "#db2777", "cmsg": "#db2777",
    "caf": "#ea580c", "menu": "#ea580c", "dish": "#ea580c", "alg": "#ea580c",
    "notif": "#475569", "audit": "#475569",
}


def box(k):
    c, r, title, kind, attrs = E[k]
    x, y = X(c), Y(r)
    h = HEAD + LH * len(attrs) + 8
    return x, y, W, h


def center(k):
    x, y, w, h = box(k)
    return x + w / 2, y + h / 2


def clip(k, tx, ty):
    """k kutusunun merkezinden (tx,ty) yönüne giden doğrunun kutu kenarıyla kesişimi."""
    cx, cy = center(k)
    x, y, w, h = box(k)
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    sx = (w / 2) / abs(dx) if dx else 1e9
    sy = (h / 2) / abs(dy) if dy else 1e9
    s = min(sx, sy)
    return cx + dx * s, cy + dy * s


# Basit ilişkiler: (a, b, ad, kard_a, kard_b, katılım_a, katılım_b)
# kard_x: x tarafındaki varlığın bu ilişkideki sayısı (1 veya N). katılım: 't' total, 'p' partial
R = [
    ("dept", "emp", "works_in", "1", "N", "p", "t"),
    ("job", "emp", "has_title", "1", "N", "p", "t"),
    ("dept", "proj", "belongs_to", "1", "N", "p", "t"),
    ("emp", "proj", "led_by", "1", "N", "p", "t"),
    ("emp", "req", "submits", "1", "N", "p", "t"),
    ("req", "step", "has (identifying)", "1", "N", "p", "t"),
    ("emp", "step", "assigned_to", "1", "N", "p", "p"),
    ("role", "step", "assigned_to_role", "1", "N", "p", "p"),
    ("deleg", "step", "used_in", "1", "N", "p", "p"),
    ("emp", "deleg", "delegates (delegator/delegate)", "1", "N", "p", "t"),
    ("exp", "item", "contains (identifying)", "1", "N", "p", "t"),
    ("cat", "item", "categorizes", "1", "N", "p", "t"),
    ("cur", "item", "priced_in", "1", "N", "p", "t"),
    ("cur", "rate", "has_rate", "1", "N", "p", "t"),
    ("item", "rfile", "has_receipt", "1", "1", "p", "t"),
    ("rfile", "rchk", "checked_by", "1", "N", "p", "t"),
    ("exp", "pay", "paid_by", "1", "1", "p", "t"),
    ("emp", "pay", "paid_by_employee", "1", "N", "p", "t"),
    ("ltype", "leave", "of_type", "1", "N", "p", "t"),
    ("ltype", "lbal", "balance_of", "1", "N", "p", "t"),
    ("emp", "lbal", "has_balance", "1", "N", "p", "t"),
    ("vhc", "veh", "assigned", "1", "N", "p", "p"),
    ("prod", "sw", "for_product", "1", "N", "p", "t"),
    ("prod", "lic", "licensed", "1", "N", "p", "t"),
    ("emp", "lic", "holds", "1", "N", "p", "t"),
    ("sw", "lic", "fulfilled_by", "1", "N", "p", "p"),
    ("emp", "csess", "opens", "1", "N", "p", "t"),
    ("csess", "cmsg", "contains", "1", "N", "p", "t"),
    ("pdoc", "pchk", "split_into (identifying)", "1", "N", "p", "t"),
    ("emp", "pdoc", "uploads", "1", "N", "p", "p"),
    ("caf", "menu", "serves", "1", "N", "p", "t"),
    ("emp", "notif", "receives", "1", "N", "p", "t"),
    ("req", "notif", "about", "1", "N", "p", "p"),
    ("emp", "audit", "performs", "1", "N", "p", "p"),
]

# M:N ve ternary ilişkiler: (ad, [bağlı varlıklar], [(varlık, kard)], nitelikler, konum(c, r))
D = [
    ("member_of", ["emp", "proj"], ["M", "N"], ["joined_at", "left_at", "role_in_project"], (1810,1760)),
    ("has_role", ["emp", "role"], ["M", "N"], [], (2200,1500)),
    ("includes", ["menu", "dish"], ["M", "N"], [], (850,2320)),
    ("contains", ["dish", "alg"], ["M", "N"], [], (1275,2330)),
    ("cites", ["cmsg", "pchk"], ["M", "N"], [], (2600,2200)),
    ("rates (ternary)", ["emp", "menu", "dish"], ["M", "N", "P"], ["rating", "comment", "rated_at"], (1250,2100)),
]


def render_entity(k):
    c, r, title, kind, attrs = E[k]
    x, y, w, h = box(k)
    col = GROUP_COLOR[k]
    out = []
    if kind == "weak":
        out.append(f'<rect x="{x-5}" y="{y-5}" width="{w+10}" height="{h+10}" rx="6" fill="none" stroke="{col}" stroke-width="2"/>')
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="#fff" stroke="{col}" stroke-width="2"/>')
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{HEAD}" rx="4" fill="{col}"/>')
    out.append(f'<text x="{x+w/2}" y="{y+20}" text-anchor="middle" class="et">{escape(title)}</text>')
    tag = {"sub": "subclass", "weak": "weak"}.get(kind)
    if tag:
        out.append(f'<text x="{x+w-6}" y="{y+11}" text-anchor="end" class="tag">{tag}</text>')
    for i, a in enumerate(attrs):
        ty = y + HEAD + 15 + i * LH
        if a.startswith("_"):
            out.append(f'<text x="{x+10}" y="{ty}" class="at key">{escape(a[1:])}</text>')
        elif a.startswith("~"):
            out.append(f'<text x="{x+10}" y="{ty}" class="at der">{escape(a[1:])}</text>')
        else:
            out.append(f'<text x="{x+10}" y="{ty}" class="at">{escape(a)}</text>')
    return "".join(out)


def label(x, y, text, cls="rl"):
    t = escape(text)
    wlab = 6.2 * len(text) + 10
    return (f'<rect x="{x-wlab/2}" y="{y-9}" width="{wlab}" height="16" rx="8" fill="#fff" stroke="#e5e7eb"/>'
            f'<text x="{x}" y="{y+3}" text-anchor="middle" class="{cls}">{t}</text>')


def card(x, y, text):
    return (f'<circle cx="{x}" cy="{y}" r="9" fill="#fff"/>'
            f'<text x="{x}" y="{y+4}" text-anchor="middle" class="cd">{text}</text>')


def render_rel(rel):
    a, b, name, ka, kb, pa, pb = rel
    ca, cb = center(a), center(b)
    pa_pt = clip(a, *cb)
    pb_pt = clip(b, *ca)
    mx, my = (pa_pt[0] + pb_pt[0]) / 2, (pa_pt[1] + pb_pt[1]) / 2
    sw = lambda p: 3.2 if p == "t" else 1.3
    out = [
        f'<line x1="{pa_pt[0]:.1f}" y1="{pa_pt[1]:.1f}" x2="{mx:.1f}" y2="{my:.1f}" stroke="#374151" stroke-width="{sw(pa)}"/>',
        f'<line x1="{mx:.1f}" y1="{my:.1f}" x2="{pb_pt[0]:.1f}" y2="{pb_pt[1]:.1f}" stroke="#374151" stroke-width="{sw(pb)}"/>',
    ]
    # kardinalite etiketi uca yakın
    def near(p, q, d=22):
        dx, dy = q[0] - p[0], q[1] - p[1]
        n = math.hypot(dx, dy) or 1
        return p[0] + dx / n * d, p[1] + dy / n * d
    qa = near(pa_pt, pb_pt)
    qb = near(pb_pt, pa_pt)
    out.append(card(qa[0], qa[1], ka))
    out.append(card(qb[0], qb[1], kb))
    return "".join(out), label(mx, my, name)


def render_diamond(d):
    name, ents, cards, attrs, (c, r) = d
    cx, cy = X(c), Y(r)
    out = []
    pts = []
    for k, kd in zip(ents, cards):
        p = clip(k, cx, cy)
        out.append(f'<line x1="{cx}" y1="{cy}" x2="{p[0]:.1f}" y2="{p[1]:.1f}" stroke="#374151" stroke-width="1.5"/>')
        dx, dy = cx - p[0], cy - p[1]
        n = math.hypot(dx, dy) or 1
        qx, qy = p[0] + dx / n * 22, p[1] + dy / n * 22
        pts.append(card(qx, qy, kd))
    out.append(f'<polygon points="{cx},{cy-26} {cx+52},{cy} {cx},{cy+26} {cx-52},{cy}" fill="#fff7ed" stroke="#9a3412" stroke-width="1.8"/>')
    short = name.replace(" (ternary)", "")
    out.append(f'<text x="{cx}" y="{cy+4}" text-anchor="middle" class="dl">{escape(short)}</text>')
    if "ternary" in name:
        out.append(f'<text x="{cx}" y="{cy+40}" text-anchor="middle" class="tag2">ternary</text>')
    for i, a in enumerate(attrs):
        out.append(f'<text x="{cx}" y="{cy+(54 if "ternary" in name else 44)+i*15}" text-anchor="middle" class="da">{escape(a)}</text>')
    return "".join(out) + "".join(pts)


def render_isa():
    # Request -> 4 alt tür
    rc = center("req")
    subs = ["leave", "exp", "veh", "sw"]
    cx = sum(center(s)[0] for s in subs) / 4
    cy = (box("leave")[1] + box("leave")[3] + box("req")[1]) / 2 + 20
    out = []
    # Request üst kenarından daireye
    rp = clip("req", cx, cy)
    out.append(f'<line x1="{rp[0]:.1f}" y1="{rp[1]:.1f}" x2="{cx:.1f}" y2="{cy+20:.1f}" stroke="#374151" stroke-width="3.2"/>')
    out.append(f'<line x1="{rp[0]-6:.1f}" y1="{rp[1]:.1f}" x2="{cx-6:.1f}" y2="{cy+20:.1f}" stroke="#374151" stroke-width="0"/>')
    for s in subs:
        sp = clip(s, cx, cy)
        out.append(f'<line x1="{cx:.1f}" y1="{cy-20:.1f}" x2="{sp[0]:.1f}" y2="{sp[1]:.1f}" stroke="#374151" stroke-width="1.5"/>')
    out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="20" fill="#fff" stroke="#374151" stroke-width="2"/>')
    out.append(f'<text x="{cx:.1f}" y="{cy+5:.1f}" text-anchor="middle" class="dl">d</text>')
    out.append(label(cx + 120, cy - 8, "request_type (ayırıcı)", "rl"))
    out.append(label(cx + 120, cy + 12, "disjoint, total", "rl"))
    return "".join(out)


RECURSIVE = [
    ("emp", "reports_to", "N", "1"),
    ("dept", "parent_of", "1", "N"),
]


def render_recursive(k, name, c1, c2):
    x, y, w, h = box(k)
    # kutunun sağından küçük bir döngü
    px, py = x + w, y + h * 0.35
    out = (f'<path d="M {px} {py} C {px+70} {py-30}, {px+70} {py+70}, {px} {py+40}" fill="none" stroke="#374151" stroke-width="1.5"/>')
    out += card(px + 12, py - 4, c1) + card(px + 12, py + 44, c2)
    out += label(px + 72, py + 20, name)
    return out


def render():
    body = []
    # çizgiler önce, kutular üstte
    labels = []
    for rel in R:
        line, lab = render_rel(rel)
        body.append(line)
        labels.append(lab)
    body.append(render_isa())
    for d in D:
        body.append(render_diamond(d))
    for k in E:
        body.append(render_entity(k))
    body.extend(labels)
    for k, name, c1, c2 in RECURSIVE:
        body.append(render_recursive(k, name, c1, c2))
    maxx = max(box(k)[0] + box(k)[2] for k in E) + 200
    maxy = max(box(k)[1] + box(k)[3] for k in E) + 120
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{maxx:.0f}" height="{maxy:.0f}" '
           f'viewBox="0 0 {maxx:.0f} {maxy:.0f}">{"".join(body)}</svg>')
    return svg, maxx, maxy


CSS = """
body{margin:0;background:#f6f7f9;font-family:-apple-system,"Helvetica Neue",Inter,Arial,sans-serif}
h1{font-size:30px;margin:24px 40px 4px;color:#1f2937}
p.sub{margin:0 40px 14px;color:#6b7280;font-size:15px}
.legend{display:flex;gap:28px;margin:0 40px 10px;font-size:14px;color:#374151;flex-wrap:wrap;align-items:center}
.legend span.sw{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:6px;vertical-align:-1px}
text{font-family:-apple-system,"Helvetica Neue",Inter,Arial,sans-serif}
.et{font-size:15px;font-weight:700;fill:#fff}
.tag{font-size:9.5px;fill:#fff;font-weight:600;opacity:.9}
.at{font-size:12.5px;fill:#1f2937}
.at.key{text-decoration:underline;font-weight:700}
.at.der{font-style:italic;fill:#6b7280}
.rl{font-size:11px;fill:#374151;font-weight:600}
.cd{font-size:12px;font-weight:800;fill:#111827}
.dl{font-size:11px;font-weight:700;fill:#7c2d12}
.da{font-size:11px;fill:#7c2d12}
.tag2{font-size:10px;fill:#9a3412;font-weight:600}
"""


def main():
    svg, w, h = render()
    legend = (
        '<div class="legend">'
        '<span><span class="sw" style="background:#2563eb"></span>Organizasyon</span>'
        '<span><span class="sw" style="background:#7c3aed"></span>Talepler ve onay</span>'
        '<span><span class="sw" style="background:#0d9488"></span>Kaynaklar</span>'
        '<span><span class="sw" style="background:#db2777"></span>AI</span>'
        '<span><span class="sw" style="background:#ea580c"></span>Yemekhane</span>'
        '<span><span class="sw" style="background:#475569"></span>İzlenebilirlik</span>'
        '<span>Çift çerçeve: zayıf varlık · Kalın çizgi: total katılım · İnce çizgi: partial · '
        'Elmas: M:N / ternary · d: disjoint specialization · Altı çizili: anahtar · İtalik: türetilmiş</span>'
        '</div>'
    )
    html = (f'<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>WorkDesk EER</title>'
            f'<style>{CSS}</style></head><body style="width:{w:.0f}px">'
            f'<h1>WorkDesk: EER Diyagramı</h1>'
            f'<p class="sub">BEM Software Technology · BIL372 · Request özelleştirmesi (disjoint, total), zayıf varlıklar, '
            f'özyinelemeli, M:N ve ternary ilişkiler</p>{legend}{svg}</body></html>')
    out = Path(__file__).with_name("eer.html")
    out.write_text(html, encoding="utf-8")
    print(out, f"yazıldı ({len(E)} varlık, {w:.0f}x{h:.0f})")


if __name__ == "__main__":
    main()
