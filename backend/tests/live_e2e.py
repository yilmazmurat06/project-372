"""Canlı uçtan uca duman testi: gerçek ODBC + yerel DB (db/seed_minimal.sql yüklü, backend/.env dolu).

Çalıştırma:  .venv/bin/python tests/live_e2e.py      (pytest tarafından toplanmaz)
İzin (bakiye düşme/iade, -5 sınırı), masraf+fiş+ödeme, yazılım lisansı, araç çakışması, rapor ve yetki sınırlarını sürer.
Seed hesaplarının parolası yalnızca yerel geliştirme içindir (db/README.md). Üretim veritabanında çalıştırmayın.
"""

import datetime as dt
import io
import random
import sys
import uuid
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from PIL import Image

from workdesk.main import app

PW = "workdesk-demo-2026"
OFFSET = random.randint(10, 3000)  # her koşuda farklı araç günü: tekrar çalıştırılabilir
today = dt.datetime.now(ZoneInfo(app.state.settings.timezone)).date()


def ok(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + (f"  [{extra}]" if extra else ""))
    if not cond:
        ok.failed += 1


ok.failed = 0

with TestClient(app, raise_server_exceptions=False) as c:
    r = c.get("/health/ready")
    ok("health/ready", r.status_code == 200, r.text[:120])
    tok = {}

    def login(u):
        r = c.post("/auth/token", data={"username": u, "password": PW})
        assert r.status_code == 200, (u, r.text)
        tok[u] = {"Authorization": "Bearer " + r.json()["access_token"]}
        return tok[u]

    for u in [
        "mert.kaya",
        "kerem.aydin",
        "ayse.demir",
        "selin.ozturk",
        "can.ozkan",
        "deniz.arslan",
        "burak.yildiz",
        "zeynep.koc",
    ]:
        login(u)
    m = tok["mert.kaya"]
    me = c.get("/me", headers=m).json()
    ok("/me", me["employee_id"] == 1042, str(me))
    d = c.get("/dashboard", headers=m)
    ok("dashboard (bool/Decimal/date serileşmesi)", d.status_code == 200, d.text[:100])
    ok("bugünün menüsü geldi", len(d.json()["today_menu"]) > 0)
    ok("bool gerçek bool", isinstance(c.get("/catalogs/leave_type", headers=m).json()[0]["is_paid"], bool))

    # Arayüzün kullandığı okuma uçları gerçek servis rolleri ve psqlODBC ile çalışmalı.
    lead, hr, admin = tok["kerem.aydin"], tok["zeynep.koc"], tok["can.ozkan"]
    ok(
        "profil adı ve departmanı",
        me["first_name"] == "Mert" and me["last_name"] == "Kaya" and me["department_name"],
    )
    result = c.get("/employees", params={"q": "MERT.KAYA"}, headers=lead).json()
    ok(
        "vekâlet için çalışan araması",
        len(result) == 1 and result[0]["employee_id"] == 1042 and "email" not in result[0],
    )
    for label, token in (("İK", hr), ("ADMIN", admin)):
        detail = c.get("/employees/1042", headers=token).json()
        ok(
            f"{label} hesap ve rolleri okur",
            detail["has_account"]
            and detail["last_login_at"]
            and detail["username"] == "mert.kaya"
            and {"role_id": 1, "code": "EMPLOYEE"} in detail["roles"],
        )
    own_balances = c.get("/leave-balances", headers=m).json()
    ok(
        "İK çalışan bakiyesini görür",
        own_balances and c.get("/employees/1042/leave-balances", headers=hr).json() == own_balances,
    )
    ok("seçilebilir proje", any(p["project_id"] == 11 for p in c.get("/me/projects", headers=m).json()))
    ok("yönetim proje listesi", any(p["project_id"] == 11 for p in c.get("/projects", headers=admin).json()))
    ok(
        "yönetim proje üyeleri",
        any(p["employee_id"] == 1042 for p in c.get("/projects/11/members", headers=admin).json()),
    )

    def first_menu_row(token):
        response = c.get("/menus", headers=token)
        response.raise_for_status()
        return response.json()[0]

    dish = first_menu_row(m)
    rating_path = f"/menus/{dish['menu_id']}/dishes/{dish['dish_id']}/rating"
    for token, value in ((m, 2), (lead, 5), (m, 4)):
        assert c.put(rating_path, headers=token, json={"rating": value}).status_code == 200
    ok(
        "yeniden okumada kişisel yemek puanı",
        first_menu_row(m)["my_rating"] == 4 and first_menu_row(lead)["my_rating"] == 5,
    )
    other = first_menu_row(hr)
    ok(
        "oy vermeyen kullanıcı yalnızca ortalamayı görür",
        other["my_rating"] is None and other["rating"] is not None,
    )

    # --- İzin: gönder, iki onay (kerem, ayse), bakiye düşer, iptalde iade
    def used_leave_days(year):
        balances = c.get("/leave-balances", headers=m).json()
        return next(b["used_days"] for b in balances if b["year"] == year and b["leave_type_id"] == 1)

    leave_start = today + dt.timedelta(days=20)
    before = used_leave_days(leave_start.year)
    r = c.post(
        "/requests",
        headers=m,
        json={
            "request_type": "LEAVE",
            "title": "izin",
            "project_id": 11,
            "leave": {
                "leave_type_id": 1,
                "start_date": str(leave_start),
                "end_date": str(leave_start + dt.timedelta(days=1)),
                "day_count": 2,
            },
        },
    )
    ok("izin taslağı", r.status_code == 201, r.text[:100])
    k = r.json()["request_id"]
    r = c.post(f"/requests/{k}/submit", headers=m)
    ok("izin gönderimi", r.status_code == 200, r.text[:100])
    ok(
        "kerem onay kutusunda görür",
        any(i["request_id"] == k for i in c.get("/approvals", headers=tok["kerem.aydin"]).json()["items"]),
    )
    r = c.post(
        f"/requests/{k}/decision", headers=tok["kerem.aydin"], json={"decision": "APPROVED", "comment": "ok"}
    )
    ok("izin adım 1", r.status_code == 200 and r.json()["status"] == "PENDING", r.text[:100])
    r = c.post(f"/requests/{k}/decision", headers=tok["ayse.demir"], json={"decision": "APPROVED"})
    ok(
        "izin son onay -> APPROVED (DB fonksiyonu)",
        r.status_code == 200 and r.json()["status"] == "APPROVED",
        r.text[:150],
    )
    after = used_leave_days(leave_start.year)
    ok("bakiye 2 gün düştü", after == before + 2, f"{before}->{after}")
    r = c.post(f"/requests/{k}/cancel", headers=m)
    ok("onaylı izin iptali", r.status_code == 200 and r.json()["status"] == "CANCELLED", r.text[:100])
    back = used_leave_days(leave_start.year)
    ok("günler iade edildi", back == before, f"{back}")

    # --- Başlamış izin: çalışan iptal edemez; gerekçeli İK düzeltmesi bir kez iade eder.
    correction_before = used_leave_days(today.year)
    r = c.post(
        "/requests", headers=m,
        json={
            "request_type": "LEAVE", "title": "İK düzeltmesi", "project_id": 11,
            "leave": {"leave_type_id": 1, "start_date": str(today), "end_date": str(today), "day_count": 1},
        },
    )
    assert r.status_code == 201, r.text
    correction_id = r.json()["request_id"]
    assert c.post(f"/requests/{correction_id}/submit", headers=m).status_code == 200
    for approver in ("kerem.aydin", "ayse.demir"):
        r = c.post(f"/requests/{correction_id}/decision", headers=tok[approver], json={"decision": "APPROVED"})
        assert r.status_code == 200, r.text
    r = c.post(f"/requests/{correction_id}/cancel", headers=m)
    ok("başlangıç günü çalışan iptali reddedilir", r.status_code == 409, r.text[:100])
    ok("reddedilen iptal gün iade etmez", used_leave_days(today.year) == correction_before + 1)
    correction_path = f"/manage/leave-requests/{correction_id}/cancel"
    reason = {"reason": "İzin kullanılmadı; İK doğruladı."}
    ok("ADMIN İK düzeltmesi yapamaz", c.post(correction_path, headers=tok["can.ozkan"], json=reason).status_code == 403)
    ok("İK gerekçesi zorunlu", c.post(correction_path, headers=tok["zeynep.koc"], json={"reason": " "}).status_code == 422)
    r = c.post(correction_path, headers=tok["zeynep.koc"], json=reason)
    ok("İK başlayan izni iptal eder", r.status_code == 200 and r.json().get("status") == "CANCELLED", r.text[:100])
    ok("İK düzeltmesi günleri iade eder", used_leave_days(today.year) == correction_before)
    ok("İK ikinci kez iade edemez", c.post(correction_path, headers=tok["zeynep.koc"], json=reason).status_code == 409)
    notifications = c.get("/notifications", headers=m).json()
    ok("İK düzeltmesi talep sahibine bildirilir", any(
        n["request_id"] == correction_id and "İK düzeltmesi" in n["message"] for n in notifications
    ))

    # --- Bakiye -5 altı: Deniz'in 14 hak, 12 kullanılan seed bakiyesi başlangıç yılına aittir.
    dz = tok["deniz.arslan"]
    r = c.post(
        "/requests",
        headers=dz,
        json={
            "request_type": "LEAVE",
            "title": "uzun izin",
            "project_id": 12,
            "leave": {
                "leave_type_id": 1,
                "start_date": str(today),
                "end_date": str(today + dt.timedelta(days=7)),
                "day_count": 8,
            },
        },
    )
    k2 = r.json()["request_id"]
    c.post(f"/requests/{k2}/submit", headers=dz).raise_for_status()
    r = c.post(f"/requests/{k2}/decision", headers=tok["ayse.demir"], json={"decision": "APPROVED"})
    print("   adım1:", r.status_code, r.text[:90])
    steps = c.get(f"/requests/{k2}", headers=dz).json()["steps"]
    print("   adımlar:", [(s["step_no"], s["approver_id"], s["status"]) for s in steps])
    nxt = [s for s in steps if s["status"] == "PENDING"]
    assert len(nxt) == 1, steps
    who = {101: "ayse.demir", 205: "kerem.aydin", 310: "selin.ozturk", None: "can.ozkan"}[nxt[0]["approver_id"]]
    r = c.post(f"/requests/{k2}/decision", headers=tok[who], json={"decision": "APPROVED"})
    ok(
        "-5 altı onay reddedilir (409 + anlamlı mesaj)",
        r.status_code == 409 and "-5" in r.json()["detail"],
        r.text[:140],
    )
    ok(
        "reddedilen onayda talep PENDING kaldı",
        c.get(f"/requests/{k2}", headers=dz).json()["status"] == "PENDING",
    )
    if r.status_code == 409:
        c.post(f"/requests/{k2}/cancel", headers=dz).raise_for_status()

    # --- Masraf: EUR + TRY, fiş, 3 adım, ödeme
    png = io.BytesIO()
    Image.new("RGB", (9, 9), "blue").save(png, "PNG")
    r = c.post(
        "/requests",
        headers=m,
        json={
            "request_type": "EXPENSE",
            "title": "Berlin",
            "project_id": 11,
            "expense": {"business_purpose": "Müşteri"},
        },
    )
    k3 = r.json()["request_id"]
    for n, (cur, amt) in enumerate([("EUR", "64.50"), ("TRY", "850.00")], 1):
        r = c.put(
            f"/requests/{k3}/items/{n}",
            headers=m,
            json={
                "category_id": 1,
                "spent_on": str(today - dt.timedelta(days=2)),
                "merchant": "X",
                "amount": amt,
                "currency_code": cur,
            },
        )
        assert r.status_code == 200, r.text
        r = c.put(
            f"/requests/{k3}/items/{n}/receipt",
            headers=m,
            files={"file": (f"f{n}.png", png.getvalue() + uuid.uuid4().bytes, "image/png")},
        )
        assert r.status_code == 200, r.text
    r = c.post(f"/requests/{k3}/submit", headers=m)
    ok("masraf gönderimi (kur LATERAL ile)", r.status_code == 200, r.text[:100])
    c.post(f"/requests/{k3}/decision", headers=tok["kerem.aydin"], json={"decision": "APPROVED"})
    r = c.post(f"/requests/{k3}/decision", headers=tok["burak.yildiz"], json={"decision": "APPROVED"})
    ok("finans rol adımı (burak, FINANCE üyesi)", r.status_code == 200, r.text[:100])
    st = c.get(f"/requests/{k3}", headers=m).json()["status"]
    print("   durum:", st)
    r = c.get("/payments/pending", headers=tok["selin.ozturk"])
    ok(
        "ödeme bekleyenler (finance havuzu)",
        r.status_code == 200 and any(i["request_id"] == k3 for i in r.json()),
        r.text[:80],
    )
    r = c.post(f"/requests/{k3}/payment", headers=tok["selin.ozturk"], json={"bank_ref": "E2E-1"})
    ok("ödeme kaydı", r.status_code == 200, r.text[:100])
    ok("masraf FULFILLED", c.get(f"/requests/{k3}", headers=m).json()["status"] == "FULFILLED")
    r = c.post(f"/requests/{k3}/payment", headers=tok["selin.ozturk"], json={"bank_ref": "E2E-2"})
    ok("ikinci ödeme reddedilir", r.status_code == 409, r.text[:80])
    r = c.get("/reports/department-spend", headers=tok["selin.ozturk"])
    ok("rapor view (reporting havuzu)", r.status_code == 200, r.text[:100])

    # --- Yazılım: lisans
    r = c.post(
        "/requests",
        headers=m,
        json={
            "request_type": "SOFTWARE",
            "title": "IDE",
            "project_id": 11,
            "software": {"product_id": 1, "seat_count": 1, "duration_months": 12},
        },
    )
    k4 = r.json()["request_id"]
    c.post(f"/requests/{k4}/submit", headers=m)
    c.post(f"/requests/{k4}/decision", headers=tok["kerem.aydin"], json={"decision": "APPROVED"})
    r = c.post(f"/requests/{k4}/decision", headers=tok["can.ozkan"], json={"decision": "APPROVED"})
    ok(
        "yazılım son onay -> FULFILLED",
        r.status_code == 200 and r.json()["status"] == "FULFILLED",
        r.text[:100],
    )
    r = c.get("/licenses", headers=m)
    ok("lisans açıldı", r.status_code == 200 and len(r.json()) >= 1, r.text[:100])

    # --- Araç + çakışma
    def vehicle(title, hours):
        s = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=OFFSET, hours=hours)
        r = c.post(
            "/requests",
            headers=m,
            json={
                "request_type": "VEHICLE",
                "title": title,
                "project_id": 11,
                "vehicle": {
                    "start_at": s.isoformat(),
                    "end_at": (s + dt.timedelta(hours=4)).isoformat(),
                    "destination": "Gebze",
                },
            },
        )
        kk = r.json()["request_id"]
        c.post(f"/requests/{kk}/submit", headers=m)
        c.post(f"/requests/{kk}/decision", headers=tok["kerem.aydin"], json={"decision": "APPROVED"})
        return kk

    a, b = vehicle("A", 0), vehicle("B", 1)
    r = c.post(
        f"/requests/{a}/decision", headers=tok["can.ozkan"], json={"decision": "APPROVED", "vehicle_id": 1}
    )
    ok("araç ataması", r.status_code == 200 and r.json()["status"] == "APPROVED", r.text[:100])
    r = c.post(
        f"/requests/{b}/decision", headers=tok["can.ozkan"], json={"decision": "APPROVED", "vehicle_id": 1}
    )
    ok("çakışan araç 409 (exclusion)", r.status_code == 409, r.text[:120])
    r = c.get(
        "/vehicles/1/calendar",
        params={"start": str(today + dt.timedelta(days=OFFSET - 1)),
                "end": str(today + dt.timedelta(days=OFFSET + 2))},
        headers=m,
    )
    ok("araç takvimi", r.status_code == 200 and len(r.json()) >= 1, r.text[:80])

    # --- Yetki sınırları
    r = c.post(f"/requests/{k3}/payment", headers=m, json={"bank_ref": "x"})
    ok("çalışan ödeme yapamaz (403)", r.status_code == 403)
    ok("başkasının talebi 404", c.get(f"/requests/{k}", headers=dz).status_code == 404)
print("\nBAŞARISIZ:", ok.failed)
sys.exit(1 if ok.failed else 0)
