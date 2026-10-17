"""TABLOLAR.md'deki şemayı tek sayfalık bir HTML posterine dönüştürür.

Kullanım:
    python3 docs/diagram/build_schema.py
Çıktı: docs/diagram/sema.html (PNG/PDF'e headless Chrome ile çevrilir)
"""
from html import escape
from pathlib import Path

GROUPS = [
    ("org", "Organizasyon", "#2563eb"),
    ("req", "Talepler ve Onay Akışı", "#7c3aed"),
    ("res", "Kaynaklar", "#0d9488"),
    ("ai", "AI: Fiş Kontrolü ve BEM Asistan", "#db2777"),
    ("caf", "Yemekhane", "#ea580c"),
    ("log", "İzlenebilirlik", "#475569"),
]

# Kolon: (ad, tip, anahtarlar, FK hedefi). Anahtarlar: P = PK, F = FK, U = UNIQUE, u = bileşik UNIQUE
T = {}


def table(group, name, kind, volume, cols):
    T[name] = dict(group=group, kind=kind, volume=volume, cols=cols)


# 1. Organizasyon
table("org", "department", None, None, [
    ("dept_id", "SERIAL", "P", None),
    ("name", "VARCHAR(100)", "U", None),
    ("parent_dept_id", "INT", "F", "department"),
    ("head_employee_id", "INT", "F", "employee"),
])
table("org", "job_title", None, None, [
    ("job_title_id", "SERIAL", "P", None),
    ("name", "VARCHAR(100)", "U", None),
    ("level", "SMALLINT", "", None),
])
table("org", "employee", None, "~3K", [
    ("employee_id", "SERIAL", "P", None),
    ("first_name", "VARCHAR(50)", "", None),
    ("last_name", "VARCHAR(50)", "", None),
    ("email", "VARCHAR(120)", "U", None),
    ("phone", "VARCHAR(20)", "", None),
    ("hire_date", "DATE", "", None),
    ("dept_id", "INT", "F", "department"),
    ("manager_id", "INT", "F", "employee"),
    ("job_title_id", "INT", "F", "job_title"),
    ("employment_type", "VARCHAR(20)", "", None),
    ("is_active", "BOOLEAN", "", None),
])
table("org", "user_account", "1:1", None, [
    ("employee_id", "INT", "PF", "employee"),
    ("username", "VARCHAR(50)", "U", None),
    ("password_hash", "VARCHAR(255)", "", None),
    ("last_login_at", "TIMESTAMPTZ", "", None),
])
table("org", "app_role", None, None, [
    ("role_id", "SERIAL", "P", None),
    ("code", "VARCHAR(20)", "U", None),
])
table("org", "employee_role", "M:N", None, [
    ("employee_id", "INT", "PF", "employee"),
    ("role_id", "INT", "PF", "app_role"),
])
table("org", "project", None, None, [
    ("project_id", "SERIAL", "P", None),
    ("code", "VARCHAR(20)", "U", None),
    ("name", "VARCHAR(120)", "", None),
    ("dept_id", "INT", "F", "department"),
    ("lead_employee_id", "INT", "F", "employee"),
    ("start_date", "DATE", "", None),
    ("end_date", "DATE", "", None),
    ("status", "VARCHAR(20)", "", None),
])
table("org", "project_member", "M:N", None, [
    ("project_id", "INT", "PF", "project"),
    ("employee_id", "INT", "PF", "employee"),
    ("joined_at", "DATE", "P", None),
    ("left_at", "DATE", "", None),
    ("role_in_project", "VARCHAR(50)", "", None),
])

# 2. Talepler
table("req", "request", "superclass", "~300K", [
    ("request_id", "BIGSERIAL", "P", None),
    ("requester_id", "INT", "F", "employee"),
    ("project_id", "INT", "F", "project"),
    ("request_type", "VARCHAR(10)", "", None),
    ("title", "VARCHAR(150)", "", None),
    ("description", "TEXT", "", None),
    ("priority", "VARCHAR(10)", "", None),
    ("status", "VARCHAR(12)", "", None),
    ("created_at", "TIMESTAMPTZ", "", None),
    ("updated_at", "TIMESTAMPTZ", "", None),
    ("closed_at", "TIMESTAMPTZ", "", None),
])
table("req", "leave_request", "subclass", None, [
    ("request_id", "BIGINT", "PF", "request"),
    ("request_type", "VARCHAR(10)", "", None),
    ("leave_type_id", "INT", "F", "leave_type"),
    ("start_date", "DATE", "", None),
    ("end_date", "DATE", "", None),
    ("day_count", "SMALLINT", "", None),
    ("balance_applied", "BOOLEAN", "", None),
])
table("req", "expense_request", "subclass", None, [
    ("request_id", "BIGINT", "PF", "request"),
    ("request_type", "VARCHAR(10)", "", None),
    ("business_purpose", "VARCHAR(255)", "", None),
    ("trip_start", "DATE", "", None),
    ("trip_end", "DATE", "", None),
])
table("req", "expense_item", "weak", "~250K", [
    ("request_id", "BIGINT", "PF", "expense_request"),
    ("item_no", "SMALLINT", "P", None),
    ("category_id", "INT", "F", "expense_category"),
    ("spent_on", "DATE", "", None),
    ("merchant", "VARCHAR(120)", "", None),
    ("amount", "NUMERIC(12,2)", "", None),
    ("currency_code", "CHAR(3)", "F", "currency"),
    ("description", "VARCHAR(255)", "", None),
])
table("req", "vehicle_request", "subclass", None, [
    ("request_id", "BIGINT", "PF", "request"),
    ("request_type", "VARCHAR(10)", "", None),
    ("vehicle_id", "INT", "F", "vehicle"),
    ("start_at", "TIMESTAMPTZ", "", None),
    ("end_at", "TIMESTAMPTZ", "", None),
    ("destination", "VARCHAR(150)", "", None),
    ("purpose", "VARCHAR(255)", "", None),
    ("is_active", "BOOLEAN", "", None),
])
table("req", "software_request", "subclass", None, [
    ("request_id", "BIGINT", "PF", "request"),
    ("request_type", "VARCHAR(10)", "", None),
    ("product_id", "INT", "F", "software_product"),
    ("seat_count", "SMALLINT", "", None),
    ("duration_months", "SMALLINT", "", None),
    ("justification", "TEXT", "", None),
])
table("req", "approval_rule", None, None, [
    ("rule_id", "SERIAL", "P", None),
    ("request_type", "VARCHAR(10)", "u", None),
    ("step_no", "SMALLINT", "u", None),
    ("approver_kind", "VARCHAR(15)", "", None),
    ("min_amount", "NUMERIC(12,2)", "", None),
])
table("req", "approval_step", "weak", "~650K", [
    ("request_id", "BIGINT", "PF", "request"),
    ("step_no", "SMALLINT", "P", None),
    ("approver_id", "INT", "F", "employee"),
    ("approver_role_id", "INT", "F", "app_role"),
    ("decided_by_id", "INT", "F", "employee"),
    ("delegation_id", "INT", "F", "approval_delegation"),
    ("status", "VARCHAR(10)", "", None),
    ("activated_at", "TIMESTAMPTZ", "", None),
    ("decided_at", "TIMESTAMPTZ", "", None),
    ("comment", "VARCHAR(500)", "", None),
])
table("req", "approval_delegation", None, None, [
    ("delegation_id", "SERIAL", "P", None),
    ("delegator_id", "INT", "F", "employee"),
    ("delegate_id", "INT", "F", "employee"),
    ("start_date", "DATE", "", None),
    ("end_date", "DATE", "", None),
    ("request_type", "VARCHAR(10)", "", None),
    ("reason", "VARCHAR(255)", "", None),
])

# 3. Kaynaklar
table("res", "leave_type", None, None, [
    ("leave_type_id", "SERIAL", "P", None),
    ("name", "VARCHAR(50)", "U", None),
    ("annual_quota", "SMALLINT", "", None),
    ("is_paid", "BOOLEAN", "", None),
])
table("res", "leave_balance", None, None, [
    ("employee_id", "INT", "PF", "employee"),
    ("leave_type_id", "INT", "PF", "leave_type"),
    ("year", "SMALLINT", "P", None),
    ("entitled_days", "NUMERIC(4,1)", "", None),
    ("used_days", "NUMERIC(4,1)", "", None),
])
table("res", "expense_category", None, None, [
    ("category_id", "SERIAL", "P", None),
    ("name", "VARCHAR(50)", "U", None),
    ("max_per_item", "NUMERIC(12,2)", "", None),
])
table("res", "reimbursement_payment", None, None, [
    ("payment_id", "SERIAL", "P", None),
    ("request_id", "BIGINT", "FU", "expense_request"),
    ("amount_try", "NUMERIC(12,2)", "", None),
    ("paid_at", "TIMESTAMPTZ", "", None),
    ("paid_by", "INT", "F", "employee"),
    ("bank_ref", "VARCHAR(50)", "", None),
])
table("res", "currency", None, None, [
    ("currency_code", "CHAR(3)", "P", None),
    ("name", "VARCHAR(50)", "", None),
    ("symbol", "VARCHAR(5)", "", None),
])
table("res", "exchange_rate", None, None, [
    ("currency_code", "CHAR(3)", "PF", "currency"),
    ("rate_date", "DATE", "P", None),
    ("rate_to_try", "NUMERIC(18,6)", "", None),
])
table("res", "vehicle", None, None, [
    ("vehicle_id", "SERIAL", "P", None),
    ("plate", "VARCHAR(15)", "U", None),
    ("brand", "VARCHAR(40)", "", None),
    ("model", "VARCHAR(40)", "", None),
    ("seats", "SMALLINT", "", None),
    ("status", "VARCHAR(15)", "", None),
])
table("res", "software_product", None, None, [
    ("product_id", "SERIAL", "P", None),
    ("vendor", "VARCHAR(80)", "u", None),
    ("name", "VARCHAR(120)", "u", None),
    ("license_model", "VARCHAR(20)", "", None),
    ("monthly_cost", "NUMERIC(10,2)", "", None),
])
table("res", "software_license", None, None, [
    ("license_id", "SERIAL", "P", None),
    ("product_id", "INT", "F", "software_product"),
    ("employee_id", "INT", "F", "employee"),
    ("request_id", "BIGINT", "F", "software_request"),
    ("start_date", "DATE", "", None),
    ("end_date", "DATE", "", None),
    ("unit_monthly_cost", "NUMERIC(10,2)", "", None),
])

# 4. Yemekhane
table("caf", "cafeteria", None, None, [
    ("cafeteria_id", "SERIAL", "P", None),
    ("name", "VARCHAR(80)", "", None),
    ("location", "VARCHAR(120)", "", None),
])
table("caf", "dish", None, None, [
    ("dish_id", "SERIAL", "P", None),
    ("name", "VARCHAR(100)", "U", None),
    ("category", "VARCHAR(30)", "", None),
    ("calories", "SMALLINT", "", None),
    ("is_vegetarian", "BOOLEAN", "", None),
])
table("caf", "allergen", None, None, [
    ("allergen_id", "SERIAL", "P", None),
    ("name", "VARCHAR(50)", "U", None),
])
table("caf", "dish_allergen", "M:N", None, [
    ("dish_id", "INT", "PF", "dish"),
    ("allergen_id", "INT", "PF", "allergen"),
])
table("caf", "daily_menu", None, None, [
    ("menu_id", "SERIAL", "P", None),
    ("cafeteria_id", "INT", "Fu", "cafeteria"),
    ("menu_date", "DATE", "u", None),
    ("meal_period", "VARCHAR(10)", "u", None),
])
table("caf", "menu_item", "M:N", None, [
    ("menu_id", "INT", "PF", "daily_menu"),
    ("dish_id", "INT", "PF", "dish"),
])
table("caf", "meal_rating", "ternary", "~300K", [
    ("employee_id", "INT", "PF", "employee"),
    ("menu_id", "INT", "PF", "menu_item"),
    ("dish_id", "INT", "PF", "menu_item"),
    ("rating", "SMALLINT", "", None),
    ("comment", "VARCHAR(255)", "", None),
    ("rated_at", "TIMESTAMPTZ", "", None),
])

# 5. AI
table("ai", "receipt_file", None, "~250K", [
    ("file_id", "BIGSERIAL", "P", None),
    ("request_id", "BIGINT", "Fu", "expense_item"),
    ("item_no", "SMALLINT", "Fu", "expense_item"),
    ("storage_path", "VARCHAR(255)", "", None),
    ("mime_type", "VARCHAR(50)", "", None),
    ("size_bytes", "INT", "", None),
    ("sha256", "CHAR(64)", "U", None),
    ("uploaded_at", "TIMESTAMPTZ", "", None),
])
table("ai", "receipt_ai_check", None, "~270K", [
    ("check_id", "BIGSERIAL", "P", None),
    ("file_id", "BIGINT", "F", "receipt_file"),
    ("model_name", "VARCHAR(80)", "", None),
    ("extracted_amount", "NUMERIC(12,2)", "", None),
    ("extracted_currency", "CHAR(3)", "", None),
    ("extracted_date", "DATE", "", None),
    ("extracted_merchant", "VARCHAR(120)", "", None),
    ("decision", "VARCHAR(12)", "", None),
    ("confidence", "NUMERIC(4,3)", "", None),
    ("reason", "TEXT", "", None),
    ("checked_at", "TIMESTAMPTZ", "", None),
])
table("ai", "policy_document", None, None, [
    ("doc_id", "SERIAL", "P", None),
    ("title", "VARCHAR(200)", "u", None),
    ("category", "VARCHAR(50)", "", None),
    ("version", "VARCHAR(10)", "u", None),
    ("effective_date", "DATE", "", None),
    ("storage_path", "VARCHAR(255)", "", None),
    ("uploaded_by", "INT", "F", "employee"),
    ("is_active", "BOOLEAN", "", None),
])
table("ai", "policy_chunk", "weak", None, [
    ("doc_id", "INT", "PF", "policy_document"),
    ("chunk_no", "SMALLINT", "P", None),
    ("content", "TEXT", "", None),
    ("embedding", "VECTOR", "", None),
])
table("ai", "chat_session", None, None, [
    ("session_id", "BIGSERIAL", "P", None),
    ("employee_id", "INT", "F", "employee"),
    ("started_at", "TIMESTAMPTZ", "", None),
    ("last_message_at", "TIMESTAMPTZ", "", None),
])
table("ai", "chat_message", None, "~300K", [
    ("message_id", "BIGSERIAL", "P", None),
    ("session_id", "BIGINT", "F", "chat_session"),
    ("sender", "VARCHAR(10)", "", None),
    ("content", "TEXT", "", None),
    ("intent", "VARCHAR(20)", "", None),
    ("latency_ms", "INT", "", None),
    ("created_at", "TIMESTAMPTZ", "", None),
])
table("ai", "chat_message_source", "M:N", None, [
    ("message_id", "BIGINT", "PF", "chat_message"),
    ("doc_id", "INT", "PF", "policy_chunk"),
    ("chunk_no", "SMALLINT", "PF", "policy_chunk"),
])

# 6. İzlenebilirlik
table("log", "notification", None, "~800K", [
    ("notification_id", "BIGSERIAL", "P", None),
    ("recipient_id", "INT", "F", "employee"),
    ("request_id", "BIGINT", "F", "request"),
    ("message", "VARCHAR(255)", "", None),
    ("is_read", "BOOLEAN", "", None),
    ("created_at", "TIMESTAMPTZ", "", None),
])
table("log", "audit_log", None, "~1M", [
    ("log_id", "BIGSERIAL", "P", None),
    ("actor_id", "INT", "F", "employee"),
    ("entity_name", "VARCHAR(50)", "", None),
    ("entity_id", "VARCHAR(50)", "", None),
    ("action", "VARCHAR(10)", "", None),
    ("old_value", "TEXT", "", None),
    ("new_value", "TEXT", "", None),
    ("created_at", "TIMESTAMPTZ", "", None),
])

COLOR = {g: c for g, _, c in GROUPS}
KIND_LABEL = {
    "superclass": "superclass", "subclass": "subclass", "weak": "weak entity",
    "M:N": "M:N", "ternary": "ternary", "1:1": "1:1 uzantı",
}


def badges(keys):
    out = []
    if "P" in keys:
        out.append('<span class="b pk">PK</span>')
    if "F" in keys:
        out.append('<span class="b fk">FK</span>')
    if "U" in keys:
        out.append('<span class="b uq">UQ</span>')
    if "u" in keys:
        out.append('<span class="b uq">UQ*</span>')
    return "".join(out)


def render_table(name, t):
    color = COLOR[t["group"]]
    tags = ""
    if t["kind"]:
        tags += f'<span class="kind">{KIND_LABEL[t["kind"]]}</span>'
    if t["volume"]:
        tags += f'<span class="vol">{t["volume"]}</span>'
    rows = []
    for col, typ, keys, ref in t["cols"]:
        ref_html = ""
        if ref:
            rc = COLOR[T[ref]["group"]]
            ref_html = f'<span class="ref" style="color:{rc}">→ {escape(ref)}</span>'
        cls = ' class="pkrow"' if "P" in keys else ""
        rows.append(
            f"<tr{cls}><td class=k>{badges(keys)}</td>"
            f"<td class=c>{escape(col)}</td><td class=t>{escape(typ)}</td>"
            f"<td class=r>{ref_html}</td></tr>"
        )
    dashed = " weak" if t["kind"] == "weak" else ""
    return (
        f'<div class="tbl{dashed}" style="--g:{color}">'
        f'<div class="th"><span class="tn">{escape(name)}</span>{tags}</div>'
        f'<table>{"".join(rows)}</table></div>'
    )


def render_group(gid, title, color):
    names = [n for n, t in T.items() if t["group"] == gid]
    body = "".join(render_table(n, T[n]) for n in names)
    return (
        f'<section class="grp" style="--g:{color}">'
        f'<h2><span class="dot"></span>{escape(title)} <small>{len(names)} tablo</small></h2>'
        f'<div class="cols">{body}</div></section>'
    )


LEGEND = """
<section class="grp legend">
  <h2>Gösterim</h2>
  <div class="lg">
    <div><span class="b pk">PK</span> Birincil anahtar (satır vurgulu)</div>
    <div><span class="b fk">FK</span> Yabancı anahtar, <b>→ tablo</b> hedefi gösterir. Rengi hedef tablonun grubudur</div>
    <div><span class="b uq">UQ</span> Tekil değer &nbsp; <span class="b uq">UQ*</span> Bileşik tekil kısıtın parçası</div>
    <div><span class="kind">weak entity</span> Kesikli çerçeve: zayıf varlık (kısmi anahtar + sahibinin PK'si)</div>
    <div><span class="kind">subclass</span> request alt türü (PK aynı zamanda FK)</div>
    <div><span class="vol">~300K</span> Sentetik veri hedefi (250K+ şartı)</div>
  </div>
  <div class="stats">
    <div><b>42</b><span>tablo</span></div>
    <div><b>11</b><span>view</span></div>
    <div><b>6</b><span>DB rolü</span></div>
    <div><b>~15</b><span>indeks</span></div>
  </div>
</section>
"""

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{background:#f6f7f9;font-family:-apple-system,"Helvetica Neue",Inter,Arial,sans-serif;color:#1f2937;padding:36px 40px 40px;width:3000px}
header{display:flex;align-items:baseline;gap:20px;margin-bottom:26px}
header h1{font-size:34px;letter-spacing:-.5px}
header p{font-size:17px;color:#6b7280}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:26px;align-items:start}
.grp{background:#fff;border:1px solid #e5e7eb;border-top:5px solid var(--g);border-radius:12px;padding:18px 18px 4px}
.grp h2{font-size:20px;margin-bottom:14px;display:flex;align-items:center;gap:10px}
.grp h2 small{font-size:13px;color:#6b7280;font-weight:500;background:#f3f4f6;border-radius:20px;padding:2px 10px}
.dot{width:12px;height:12px;border-radius:50%;background:var(--g)}
.cols{column-count:3;column-gap:14px}
.tbl{break-inside:avoid;border:1.5px solid var(--g);border-radius:8px;margin-bottom:14px;overflow:hidden;background:#fff}
.tbl.weak{border-style:dashed;border-width:2px}
.th{background:var(--g);color:#fff;padding:7px 10px;display:flex;align-items:center;gap:6px}
.tn{font:600 15px "SF Mono",Menlo,monospace;flex:1}
.kind,.vol{font-size:10.5px;font-weight:600;border-radius:4px;padding:1px 6px;white-space:nowrap}
.th .kind{background:rgba(255,255,255,.22);color:#fff}
.th .vol{background:#fff;color:var(--g)}
.legend .kind{background:#6b7280;color:#fff}
.legend .vol{background:#e5e7eb;color:#374151}
table{width:100%;border-collapse:collapse}
td{padding:3px 6px;font-size:12.5px;white-space:nowrap;border-top:1px solid #f1f2f4}
tr.pkrow td{background:color-mix(in srgb,var(--g) 9%,#fff)}
td.k{width:1%;padding-left:8px}
td.c{font-family:"SF Mono",Menlo,monospace;font-size:12.5px}
tr.pkrow td.c{font-weight:700}
td.t{color:#6b7280;font-size:11.5px}
td.r{text-align:right;padding-right:9px;font-size:11.5px;font-weight:600}
.b{display:inline-block;font-size:9.5px;font-weight:700;border-radius:3px;padding:1px 4px;margin-right:3px;line-height:1.3}
.pk{background:#fbbf24;color:#422006}
.fk{background:#e0e7ff;color:#3730a3}
.uq{background:#dcfce7;color:#166534}
.legend{border-top-color:#9ca3af}
.lg{display:grid;gap:9px;font-size:14px;margin-bottom:18px}
.lg .b{font-size:11px}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:14px}
.stats div{background:#f3f4f6;border-radius:8px;padding:10px;text-align:center}
.stats b{display:block;font-size:28px}
.stats span{font-size:13px;color:#6b7280}
"""


def build():
    g = {gid: (title, color) for gid, title, color in GROUPS}
    order = ["org", "req", "res", "ai"]
    panels = "".join(render_group(k, *g[k]) for k in order)
    html = f"""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<title>WorkDesk Veritabanı Şeması</title><style>{CSS}</style></head><body>
<header><h1>WorkDesk: Veritabanı Şeması</h1>
<p>BEM Software Technology · BIL372 · PostgreSQL 16 + pgvector</p></header>
<div class="grid">{panels}</div>
<div style="height:26px"></div>
<div class="grid">{render_group("caf", *g["caf"])}<div style="display:grid;gap:26px">{render_group("log", *g["log"])}{LEGEND}</div></div>
</body></html>"""
    out = Path(__file__).with_name("sema.html")
    out.write_text(html, encoding="utf-8")
    print(f"{out} yazıldı ({len(T)} tablo)")


if __name__ == "__main__":
    build()
