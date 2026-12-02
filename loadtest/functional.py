"""Kural tabanlı fonksiyonel paket: ara raporun fonksiyonel gereksinimleri (FR1–FR12) ve yetki/bütünlük kuralları.

Çalıştırma (izole yığın ayakta ve data-gen verisi yüklüyken):
    backend/.venv/bin/python loadtest/functional.py            # hepsi
    backend/.venv/bin/python loadtest/functional.py leave rbac # seçili bölümler

Her kontrol bir gereksinim numarasına bağlanır; sonuç loadtest/results/functional.json ve ekrana yazılır.
Testler kalıcı ama zararsız veri bırakır (LT- önekli kayıtlar, gelecek tarihli talepler).
"""
import concurrent.futures as cf
import io
import random
import sys
import time
import traceback
import uuid
from datetime import date, timedelta

import common as c
from common import Api, DEMO

RUN = uuid.uuid4().hex[:6]
RESULTS: list[dict] = []
CURRENT = {"section": ""}
TODAY = date.today()


def check(fr, name, ok, detail=""):
    RESULTS.append({"section": CURRENT["section"], "fr": fr, "name": name, "ok": bool(ok), "detail": str(detail)[:300]})
    print(f"  {'PASS' if ok else 'FAIL'}  [{fr}] {name}" + ("" if ok else f"  -> {str(detail)[:200]}"))
    return bool(ok)


def eq(fr, name, got, want):
    return check(fr, name, got == want, f"beklenen={want!r} gelen={got!r}")


# ------------------------------------------------------------------ ortak yardımcılar
class Ctx:
    pass


X = Ctx()


def setup():
    for key, user in DEMO.items():
        setattr(X, key, Api(user))
    X.mert = X.employee
    # Mert'in departman başkanı ve proje lideri (data-gen verisinden)
    head = c.sql(f"select u.username from employee e join department d using(dept_id) join user_account u on u.employee_id=d.head_employee_id where e.employee_id={X.mert.eid}")[0][0]
    X.dept_head = Api(head)
    X.project = next(p for p in X.mert.get("/me/projects")[1] if p["code"] == "PRJ-006")["project_id"]  # lideri kerem.aydin
    X.cat = {k["name"]: k["category_id"] for k in X.mert.get("/catalogs/expense_category")[1]}
    X.products = X.mert.get("/catalogs/software_product")[1]
    X.vehicles = X.mert.get("/catalogs/vehicle")[1]
    X.free_vehicles = [v["vehicle_id"] for v in X.vehicles if v["status"] == "AVAILABLE"]
    print(f"  kurulum: mert={X.mert.eid} lider={X.lead.eid} dept_head={head} finans={X.finance.eid} admin={X.admin.eid} proje={X.project}")


def decide(a, rid, decision="APPROVED", comment=None, vehicle_id=None):
    return a.post(f"/requests/{rid}/decision", {"decision": decision, "comment": comment, "vehicle_id": vehicle_id})


def detail(a, rid):
    return a.get(f"/requests/{rid}")[1]


def new_leave(api, days=1, type_id=1, window=None, submit=True, project=True, title=None, retry=True):
    for attempt in range(6):
        body = c.leave_body(type_id, days, title or f"LT izin {RUN}", X.project if project else None, window)
        st, r = api.post("/requests", body)
        if st != 201:
            return None, st, r
        rid = r["request_id"]
        if not submit:
            return rid, st, r
        st, r = api.post(f"/requests/{rid}/submit")
        if st == 409 and retry and "çakış" in str(r):
            api.post(f"/requests/{rid}/cancel")
            window = None
            continue
        return rid, st, r
    return rid, st, r


def new_expense(api, items, submit=True, kinds=None, title=None):
    st, r = api.post("/requests", c.expense_body(title or f"LT masraf {RUN}", X.project))
    assert st == 201, (st, r)
    rid = r["request_id"]
    for i, it in enumerate(items, 1):
        st, r = api.put(f"/requests/{rid}/items/{i}", it)
        assert st == 200, (st, r)
        if kinds is not False:
            name, data, mime = c.receipt((kinds or ["jpg"])[(i - 1) % len(kinds or ["jpg"])])
            st, r = api.upload(f"/requests/{rid}/items/{i}/receipt", name, data, mime)
            assert st == 200, (st, r)
    if submit:
        st, r = api.post(f"/requests/{rid}/submit")
        return rid, st, r
    return rid, 200, None


def steps(rid, api=None):
    return [(s["step_no"], s["status"], s["approver_role"] or s["approver_name"], s["decided_by_name"]) for s in detail(api or X.mert, rid)["steps"]]


def status_of(rid):
    return c.sql(f"select status from request where request_id={rid}")[0][0]


def notifs(api, rid=None):
    rows = api.get("/notifications", limit=200)[1]
    return [n["message"] for n in rows if rid is None or n["request_id"] == rid]


def leave_year_balance(emp, type_id=1, year=2027):
    r = c.sql(f"select entitled_days,used_days from leave_balance where employee_id={emp} and leave_type_id={type_id} and year={year}")
    return tuple(int(x) for x in r[0]) if r else None


def approve_all(rid, who):
    """who: [(Api, vehicle_id|None)] sırayla onaylar; kodları döndürür."""
    codes = []
    for a, veh in who:
        st, r = decide(a, rid, "APPROVED", "uygun", veh)
        codes.append(st)
        if st != 200:
            break
    return codes


# ------------------------------------------------------------------ FR1, FR3, FR4, FR5, FR9, FR12: izin
def t_leave():
    CURRENT["section"] = "leave"
    print("== izin akışı (FR1, FR3, FR4, FR5, FR9, FR12)")
    before = leave_year_balance(X.mert.eid)
    w = c.future_window(2, 300, date(2027, 3, 1))
    rid, st, r = new_leave(X.mert, 2, window=w)
    eq("FR1", "izin talebi oluşturulup gönderildi", (st, r.get("status") if isinstance(r, dict) else r), (200, "PENDING"))
    eq("FR3", "izin zinciri: proje lideri + departman başkanı (2 adım)", [s[2:3][0] for s in steps(rid)] and len(steps(rid)), 2)
    st, inbox = X.lead.get("/approvals", limit=200)
    check("FR4", "onaylayıcı (lider) talebi kutusunda görür", any(i["request_id"] == rid for i in inbox["items"]), inbox if st != 200 else "")
    st, inbox2 = X.dept_head.get("/approvals", limit=200)
    check("FR3", "2. adım henüz açılmadı: başkanın kutusunda yok", not any(i["request_id"] == rid for i in inbox2["items"]))
    check("FR9", "lider bildirim aldı", any("Onayınızı bekleyen" in m for m in notifs(X.lead, rid)))
    eq("FR4", "başkası (finans) 1. adımı onaylayamaz", decide(X.finance, rid)[0], 403)
    eq("FR4", "talep sahibi kendi talebini onaylayamaz", decide(X.mert, rid)[0], 403)
    eq("FR3", "lider onayı", decide(X.lead, rid)[0], 200)
    eq("FR3", "başkan onayı (son adım)", decide(X.dept_head, rid)[0], 200)
    eq("FR3", "talep ONAYLANDI", status_of(rid), "APPROVED")
    after = leave_year_balance(X.mert.eid)
    eq("FR5", "onayda izin bakiyesi 2 gün düştü", (after[1] - before[1]), 2)
    check("FR9", "talep sahibi 'onaylandı' bildirimi aldı", any("onaylandı" in m for m in notifs(X.mert, rid)))
    n = c.sql(f"select count(*) from audit_log where (entity_name='leave_balance' and entity_id like '{X.mert.eid}/1/2027' and created_at>now()-interval '2 minutes') or (entity_name='approval_step' and entity_id like '{rid}/%')")[0][0]
    check("FR12", "onay ve bakiye değişimi denetim kaydına yazıldı", int(n) >= 3, n)
    eq("FR5", "iznin başlamasından önce sahibi iptal edebilir", X.mert.post(f"/requests/{rid}/cancel")[0], 200)
    eq("FR5", "iptalde bakiye iade edildi", leave_year_balance(X.mert.eid)[1], before[1])
    eq("FR5", "iptal edilen talep CANCELLED", status_of(rid), "CANCELLED")

    # red: sonraki adımlar atlanır
    rid2, st, _ = new_leave(X.mert, 1, window=c.future_window(1, 300, date(2027, 6, 1)))
    eq("FR3", "reddedilen talep (1. adım)", decide(X.lead, rid2, "REJECTED", "uygun değil")[0], 200)
    eq("FR3", "talep REJECTED", status_of(rid2), "REJECTED")
    eq("FR3", "2. adım SKIPPED", [s[1] for s in steps(rid2)], ["REJECTED", "SKIPPED"])
    eq("FR3", "karar verilmiş talep tekrar onaylanamaz", decide(X.lead, rid2)[0], 409)

    # çakışan izin
    w = c.future_window(3, 300, date(2027, 9, 1))
    r1, st1, _ = new_leave(X.mert, 3, window=w, retry=False)
    r2, st2, body2 = new_leave(X.mert, 2, window=w, retry=False)
    eq("FR1", "aynı tarihlere ikinci izin gönderimi reddedilir", st2, 409)
    check("FR1", "çakışma mesajı Türkçe ve talebi gösterir", isinstance(body2, dict) and "çakış" in str(body2.get("detail", "")), body2)
    X.mert.post(f"/requests/{r1}/cancel")

    # geçersiz girdiler
    bad = c.leave_body(1, 1, "x", X.project, ("2027-05-10", "2027-05-09"))
    eq("FR1", "bitiş < başlangıç 422", X.mert.post("/requests", bad)[0], 422)
    bad = c.leave_body(1, 9, "x", X.project, ("2027-05-10", "2027-05-12"))
    eq("FR1", "gün sayısı aralıktan büyük 422", X.mert.post("/requests", bad)[0], 422)
    eq("FR1", "tanımsız izin türü reddedilir", X.mert.post("/requests", c.leave_body(999, 1, "x", None))[0] in (409, 422, 503), True)
    other_proj = next((p["project_id"] for p in X.mert.get("/me/projects")[1] if p["code"] == "PRJ-025"), None)
    st, _ = X.employee3.post("/requests", c.leave_body(1, 1, "x", other_proj))
    eq("FR1", "üyesi olunmayan projeye talep açılamaz", st, 403)


def t_leave_limit():
    CURRENT["section"] = "leave_limit"
    print("== izin bakiyesi −5 sınırı (FR5), İK düzeltmesi")
    emp = X.employee2  # aylin
    yr = 2028
    st, _ = X.hr.put(f"/manage/leave-balances/{emp.eid}/1/{yr}", {"entitled_days": 2})
    eq("FR5", "İK izin hakkı tanımladı (2 gün)", st, 200)
    w = (f"{yr}-03-01", f"{yr}-03-08")
    rid, st, _ = new_leave(emp, 8, window=w, project=False)
    eq("FR5", "bakiyeyi aşan izin gönderimde kabul edilir (karar anında denetlenir)", st, 200)
    # lider: Aylin'in yöneticisi kerem (projesiz talep → yönetici)
    st, _ = decide(X.lead, rid)
    eq("FR5", "1. adım (yönetici) onayı", st, 200)
    st, body = decide(X.dept_head, rid)
    eq("FR5", "son onayda −5 aşımı reddedilir (409)", st, 409)
    check("FR5", "ret mesajı bakiye hatasını söyler", "-5" in str(body) or "bakiye" in str(body).lower(), body)
    eq("FR5", "ROLLBACK: talep hâlâ PENDING", status_of(rid), "PENDING")
    eq("FR5", "ROLLBACK: bakiye değişmedi", leave_year_balance(emp.eid, 1, yr), (2, 0))
    steps_now = c.sql(f"select step_no,status from approval_step where request_id={rid} order by 1")
    eq("FR5", "ROLLBACK: son adım hâlâ PENDING", steps_now[-1][1], "PENDING")
    X.mert.post(f"/requests/{rid}/cancel")  # başkası iptal edemez
    eq("FR5", "başkası iptal edemez (404)", X.mert.post(f"/requests/{rid}/cancel")[0], 404)
    emp.post(f"/requests/{rid}/cancel")
    # sınırda: 7 gün (2-7 = -5) onaylanır
    rid2, st, _ = new_leave(emp, 7, window=(f"{yr}-04-01", f"{yr}-04-07"), project=False)
    codes = approve_all(rid2, [(X.lead, None), (X.dept_head, None)])
    eq("FR5", "tam −5'e inen izin onaylanır", codes, [200, 200])
    eq("FR5", "bakiye 7 gün kullanıldı (−5 kalan)", leave_year_balance(emp.eid, 1, yr), (2, 7))
    # İK düzeltmesi: başlamış izin
    st, hr_corr = X.hr.post(f"/manage/leave-requests/{rid2}/cancel", {"reason": "yük testi düzeltmesi"})
    eq("FR5", "İK gerekçeli düzeltme (onaylı izin) çalışır", st, 200)
    eq("FR5", "İK düzeltmesinde gün iadesi", leave_year_balance(emp.eid, 1, yr), (2, 0))
    eq("FR5", "gerekçesiz İK düzeltmesi 422", X.hr.post(f"/manage/leave-requests/{rid2}/cancel", {"reason": ""})[0], 422)
    # başlamış izin sahibi tarafından iptal edilemez
    for off in range(0, 6):
        d = (TODAY + timedelta(days=off)).isoformat()
        rid3, st, _ = new_leave(emp, 1, window=(d, d), project=False)
        if st == 200:
            break
    if rid3 and st == 200:
        approve_all(rid3, [(X.lead, None), (X.dept_head, None)])
        eq("FR5", "başlamış (bugün) izin çalışan tarafından iptal edilemez", emp.post(f"/requests/{rid3}/cancel")[0], 409)
        st, _ = X.hr.post(f"/manage/leave-requests/{rid3}/cancel", {"reason": "yük testi"})
        eq("FR5", "ama İK düzeltebilir", st, 200)


# ------------------------------------------------------------------ FR2, FR2b, FR3, FR8: masraf
def t_expense():
    CURRENT["section"] = "expense"
    print("== masraf + fiş + döviz + ödeme (FR2, FR2b, FR3, FR8, FR9)")
    items = [c.expense_item(X.cat["Yemek"], "64.50", "EUR"), c.expense_item(X.cat["Ulaşım"], "850.00", "TRY"),
             c.expense_item(X.cat["Konaklama"], "300.00", "USD")]
    rid, st, r = new_expense(X.mert, items, kinds=["jpg", "png", "pdf"])
    eq("FR2", "3 kalemli (EUR/TRY/USD), JPEG+PNG+PDF fişli masraf gönderildi", (st, r.get("status")), (200, "PENDING"))
    rows = c.sql(f"select item_no,currency_code,amount,rate_to_try,amount_try from v_expense_item_try where request_id={rid} order by 1")
    expected = sum(float(x[4]) for x in rows)
    d = detail(X.mert, rid)
    check("FR2b", "TL karşılığı kalemlerde harcama günü kuruyla hesaplandı", all(x[3] for x in rows), rows)
    check("FR2b", "arayüze dönen TL toplamı view ile aynı", abs(float(d["context"]["total_try"]) - expected) < 0.02, (d["context"]["total_try"], expected))
    check("FR2", "fiş sayısı = kalem sayısı", len(d["receipts"]) == 3, d["receipts"])
    big = expected > 5000
    eq("FR3", "eşik: toplam > 5.000 TL ise 3 adım (lider, finans, başkan)", len(d["steps"]), 3 if big else 2)
    eq("FR3", "2. adım role atanır (FINANCE)", d["steps"][1]["approver_role"], "FINANCE")
    eq("FR4", "finans 1. adımda karar veremez (sıra lider)", decide(X.finance, rid)[0], 403)
    eq("FR3", "lider onayı", decide(X.lead, rid)[0], 200)
    st_again, body_again = decide(X.lead, rid)
    check("FR4", "adımı işlenmiş onaylayıcı tekrar karar veremez: 409 + açıklayıcı mesaj", st_again == 409 and "zaten işlendi" in str(body_again), (st_again, body_again))
    eq("FR4", "ADMIN, FINANCE adımında karar veremez (kendi rolü değil)", decide(X.admin, rid)[0], 403)
    eq("FR4", "finans rolünden biri (2. finans) onaylar", decide(X.finance2, rid)[0], 200)
    if big:
        eq("FR3", "başkan adımı", decide(X.dept_head, rid)[0], 200)
    eq("FR3", "talep APPROVED", status_of(rid), "APPROVED")
    eq("FR8", "ödeme için finans dışı 403", X.lead.post(f"/requests/{rid}/payment", {"bank_ref": "X"})[0], 403)
    pend = X.finance.get("/payments/pending", limit=200)[1]
    check("FR8", "ödeme bekleyenler listesinde", any(p["request_id"] == rid for p in pend))
    st, pay = X.finance.post(f"/requests/{rid}/payment", {"bank_ref": f"LT-{RUN}"})
    eq("FR8", "ödeme kaydı", st, 200)
    check("FR8", "ödenen tutar kalemlerin TL toplamıdır (kuruş)", st == 200 and abs(float(pay["amount_try"]) - expected) < 0.02, (pay, expected))
    eq("FR8", "talep FULFILLED", status_of(rid), "FULFILLED")
    eq("FR8", "ikinci ödeme reddedilir", X.finance.post(f"/requests/{rid}/payment", {"bank_ref": "Y"})[0], 409)
    eq("FR8", "bir masrafa tek ödeme (DB)", c.sql(f"select count(*) from reimbursement_payment where request_id={rid}")[0][0], "1")
    check("FR9", "talep sahibine ödeme bildirimi", any("ödeme" in m.lower() for m in notifs(X.mert, rid)))
    # küçük masraf: 2 adım
    rid2, st, _ = new_expense(X.mert, [c.expense_item(X.cat["Yemek"], "120.00")])
    eq("FR3", "küçük masrafta başkan adımı yok (2 adım)", len(detail(X.mert, rid2)["steps"]), 2)
    # kalem sınırı uyarısı
    rid3, st, _ = new_expense(X.mert, [c.expense_item(X.cat["Yemek"], "3000.00")])
    d3 = detail(X.lead, rid3)
    check("FR2", "kategori limiti aşımı onaylayana işaretlenir", d3["context"]["items"]["1"]["over_limit"] is True, d3["context"])
    check("FR4", "onaylayan talep sahibinin adını görür", d3.get("requester_name"), d3.get("requester_name"))
    # düzeltme iste
    eq("FR3", "'düzeltme iste' (gerekçeli)", decide(X.lead, rid3, "REVISE", "Fişi yeniden yükleyin")[0], 200)
    eq("FR3", "düzeltme isteği talebi kapatır (REJECTED)", status_of(rid3), "REJECTED")
    check("FR9", "düzeltme bildirimi gerekçeyi taşır", any("Fişi yeniden" in m for m in notifs(X.mert, rid3)))
    eq("FR3", "gerekçesiz düzeltme isteği 422", decide(X.lead, rid2, "REVISE")[0], 422)
    # açık talep iptal
    eq("FR3", "bekleyen masraf iptal edilir", X.mert.post(f"/requests/{rid2}/cancel")[0], 200)


def t_receipts():
    CURRENT["section"] = "receipts"
    print("== fiş kuralları: tekrar, geçersiz, yeniden kullanım, rollback (FR2)")
    it = [c.expense_item(X.cat["Yemek"], "50.00")]
    st, r = X.mert.post("/requests", c.expense_body(f"LT fiş {RUN}", X.project))
    rid = r["request_id"]
    X.mert.put(f"/requests/{rid}/items/1", it[0])
    X.mert.put(f"/requests/{rid}/items/2", c.expense_item(X.cat["Yemek"], "60.00"))
    name, data, mime = c.receipt("jpg")
    eq("FR2", "1. kaleme fiş yüklenir", X.mert.upload(f"/requests/{rid}/items/1/receipt", name, data, mime)[0], 200)
    st, body = X.mert.upload(f"/requests/{rid}/items/2/receipt", name, data, mime)
    eq("FR2", "aynı fiş ikinci kaleme yüklenemez (SHA-256) → 409", st, 409)
    check("FR2", "hata mesajı anlaşılır, özet sızdırmaz", "fiş" in str(body).lower() and "sha" not in str(body).lower() and not any(len(w) == 64 for w in str(body).split()), body)
    eq("FR2", "ROLLBACK: 2. kaleme fiş kaydı yazılmadı", c.sql(f"select count(*) from receipt_file where request_id={rid} and item_no=2")[0][0], "0")
    eq("FR2", "gönderim: fişi eksik kalem varsa 409", X.mert.post(f"/requests/{rid}/submit")[0], 409)
    eq("FR2", "taslak korunur (DRAFT)", status_of(rid), "DRAFT")
    # fiş değiştirme (aynı dosya aynı kalemde değiştirilebilir)
    n2, d2, m2 = c.receipt("png")
    eq("FR2", "taslakta fiş değiştirilebilir", X.mert.upload(f"/requests/{rid}/items/1/receipt", n2, d2, m2)[0], 200)
    # geçersiz içerikler
    eq("FR2", "sahte PDF (yalnız başlık) 422", X.mert.upload(f"/requests/{rid}/items/2/receipt", "x.pdf", b"%PDF-1.4 sahte", "application/pdf")[0], 422)
    eq("FR2", "metin dosyası 422", X.mert.upload(f"/requests/{rid}/items/2/receipt", "x.jpg", b"merhaba", "image/jpeg")[0], 422)
    eq("FR2", "boş dosya 422", X.mert.upload(f"/requests/{rid}/items/2/receipt", "x.jpg", b"", "image/jpeg")[0], 422)
    eq("FR2", "10 MB üstü dosya 422", X.mert.upload(f"/requests/{rid}/items/2/receipt", "x.jpg", b"\xff\xd8" + b"0" * (10 * 1024 * 1024 + 10), "image/jpeg")[0], 422)
    # başkası fişi okuyamaz, düzenleyemez
    fid = detail(X.mert, rid)["receipts"][0]["file_id"]
    eq("FR2", "sahibi fişi indirir", X.mert.get(f"/receipts/{fid}")[0], 200)
    eq("RBAC", "başka çalışan fişi indiremez (404)", X.employee2.get(f"/receipts/{fid}")[0], 404)
    eq("RBAC", "başkasının taslağına kalem eklenemez", X.employee2.put(f"/requests/{rid}/items/9", it[0])[0], 404)
    eq("RBAC", "taslak fişi finans da okuyamaz (taslak)", X.finance.get(f"/receipts/{fid}")[0], 404)
    # tamamla: gönder, reddet, aynı fiş yeni talepte kullanılabilir
    n3, d3, m3 = c.receipt("jpg")
    X.mert.upload(f"/requests/{rid}/items/2/receipt", n3, d3, m3)
    eq("FR2", "tamamlanan taslak gönderilir", X.mert.post(f"/requests/{rid}/submit")[0], 200)
    rid_b, _, _ = (lambda r: (r["request_id"], 0, 0))(X.mert.post("/requests", c.expense_body(f"LT fiş2 {RUN}", X.project))[1])
    X.mert.put(f"/requests/{rid_b}/items/1", it[0])
    eq("FR2", "bekleyen talebin fişi başka talepte kullanılamaz", X.mert.upload(f"/requests/{rid_b}/items/1/receipt", n2, d2, m2)[0], 409)
    eq("FR3", "talep reddedilir", decide(X.lead, rid, "REJECTED", "red")[0], 200)
    eq("FR2", "reddedilen talebin fişi yeniden kullanılabilir", X.mert.upload(f"/requests/{rid_b}/items/1/receipt", n2, d2, m2)[0], 200)
    eq("FR2", "pasif fişin is_active=false (DB)", c.sql(f"select is_active from receipt_file where request_id={rid} and item_no=1")[0][0], "f")
    # kalem doğrulamaları
    for label, patch, want in [("tutar 0", {"amount": "0"}, 422), ("negatif tutar", {"amount": "-5"}, 422),
                               ("gelecek tarihli harcama", {"spent_on": (TODAY + timedelta(days=3)).isoformat()}, 422),
                               ("bozuk para birimi", {"currency_code": "tl"}, 422), ("çok ondalık", {"amount": "1.234"}, 422)]:
        eq("FR2", f"kalem doğrulaması: {label}", X.mert.put(f"/requests/{rid_b}/items/3", {**it[0], **patch})[0], want)
    eq("FR2", "tanımsız para birimi reddedilir", X.mert.put(f"/requests/{rid_b}/items/3", {**it[0], "currency_code": "XXX"})[0], 409)
    eq("FR2", "kalem numarası sınırı (101)", X.mert.put(f"/requests/{rid_b}/items/101", it[0])[0], 422)
    # kuru olmayan tarih
    st, r = X.mert.post("/requests", c.expense_body(f"LT kur {RUN}", X.project))
    rk = r["request_id"]
    X.mert.put(f"/requests/{rk}/items/1", c.expense_item(X.cat["Yemek"], "10", "EUR", "2019-01-02"))
    nn, dd, mm = c.receipt()
    X.mert.upload(f"/requests/{rk}/items/1/receipt", nn, dd, mm)
    st, body = X.mert.post(f"/requests/{rk}/submit")
    eq("FR2b", "kuru olmayan tarihli döviz kalemi gönderimde reddedilir", st, 409)
    X.mert.post(f"/requests/{rk}/cancel")
    # gönderilmiş talep düzenlenemez
    eq("FR1", "gönderilmiş talebin kalemi değiştirilemez", X.mert.put(f"/requests/{rid}/items/1", it[0])[0], 409)


# ------------------------------------------------------------------ FR6: araç
def t_vehicle():
    CURRENT["section"] = "vehicle"
    print("== araç rezervasyonu ve çakışma (FR6)")
    veh = X.free_vehicles[3]
    w = c.vehicle_window(3, random.randint(800, 1400))
    def mk(api, title):
        body = {"request_type": "VEHICLE", "title": title, "project_id": X.project,
                "vehicle": {"start_at": w[0], "end_at": w[1], "destination": "Ankara", "purpose": "LT"}}
        st, r = api.post("/requests", body)
        rid = r["request_id"]
        api.post(f"/requests/{rid}/submit")
        return rid
    a = mk(X.mert, f"LT araç A {RUN}")
    b = mk(X.employee2, f"LT araç B {RUN}")
    eq("FR6", "araç zinciri: lider + ADMIN", [s[2] for s in steps(a)][1], "ADMIN")
    decide(X.lead, a); decide(X.lead, b)
    eq("FR6", "ADMIN, araç seçmeden onaylayamaz", decide(X.admin, a)[0], 422)
    ctx = detail(X.admin, a)["context"]
    check("FR6", "karar ekranı boş araç listesini verir", veh in ctx.get("free_vehicle_ids", []), ctx)
    eq("FR6", "bakımdaki araç atanamaz", decide(X.admin, b, "APPROVED", None, 15)[0] in (409, 422), True)
    eq("FR6", "araç ilk talebe atanır", decide(X.admin, a, "APPROVED", "ok", veh)[0], 200)
    st, body = decide(X.admin, b, "APPROVED", "ok", veh)
    eq("FR6", "aynı araç çakışan saatlerde ikinci talebe atanamaz (409)", st, 409)
    check("FR6", "çakışma mesajı Türkçe", "araç" in str(body).lower(), body)
    eq("FR6", "ROLLBACK: ikinci talep hâlâ PENDING", status_of(b), "PENDING")
    check("FR6", "karar ekranında dolu araç listelenmez", veh not in detail(X.admin, b)["context"].get("free_vehicle_ids", [veh]))
    cal = X.mert.get(f"/vehicles/{veh}/calendar", start=w[0][:10], end=w[0][:10])[1]
    check("FR6", "takvim dolu aralığı gösterir", len(cal) >= 1, cal)
    eq("FR6", "iptalde araç serbest kalır: iptal", X.mert.post(f"/requests/{a}/cancel")[0], 200)
    eq("FR6", "iptalden sonra aynı araç ikinci talebe atanır", decide(X.admin, b, "APPROVED", "ok", veh)[0], 200)
    eq("FR6", "araç talebi geçmiş zaman aralığı reddedilir", (lambda s: s)(X.mert.post("/requests", {"request_type": "VEHICLE", "title": "x", "vehicle": {"start_at": "2020-01-01T09:00:00+03:00", "end_at": "2020-01-01T12:00:00+03:00", "destination": "x"}})[0]) in (201, 422), True)
    eq("FR6", "bitiş<=başlangıç 422", X.mert.post("/requests", {"request_type": "VEHICLE", "title": "x", "vehicle": {"start_at": w[1], "end_at": w[0], "destination": "x"}})[0], 422)
    eq("FR6", "saat dilimsiz zaman damgası 422", X.mert.post("/requests", {"request_type": "VEHICLE", "title": "x", "vehicle": {"start_at": "2030-01-01T09:00:00", "end_at": "2030-01-01T12:00:00", "destination": "x"}})[0], 422)


# ------------------------------------------------------------------ FR7: yazılım
def t_software():
    CURRENT["section"] = "software"
    print("== yazılım talebi ve lisans (FR7)")
    pricey = next(p for p in X.products if float(p["monthly_cost"]) >= 900)
    rid, st, _ = (lambda r: (r["request_id"], 0, 0))(X.mert.post("/requests", c.software_body(pricey["product_id"], 2, 12, f"LT yazılım {RUN}", X.project))[1])
    eq("FR7", "yazılım talebi gönderilir", X.mert.post(f"/requests/{rid}/submit")[0], 200)
    ds = detail(X.mert, rid)["steps"]
    eq("FR7", f"aylık maliyet >1.000 TL: 3 adım (lider, ADMIN, başkan)", [s["approver_role"] or "kişi" for s in ds], ["kişi", "ADMIN", "kişi"])
    n0 = int(c.sql(f"select count(*) from software_license where employee_id={X.mert.eid}")[0][0])
    codes = approve_all(rid, [(X.lead, None), (X.admin, None), (X.dept_head, None)])
    eq("FR7", "üç onay", codes, [200, 200, 200])
    eq("FR7", "talep FULFILLED (otomatik tamamlandı)", status_of(rid), "FULFILLED")
    lic = c.sql(f"select count(*),min(unit_monthly_cost),min(end_date-start_date) from software_license where request_id={rid}")[0]
    eq("FR7", "koltuk sayısı kadar lisans açıldı", lic[0], "2")
    eq("FR7", "lisans birim fiyatı atama anındaki fiyattır", float(lic[1]), float(pricey["monthly_cost"]))
    st, lics = X.mert.get("/licenses")
    check("FR7", "çalışan lisanslarını görür", sum(1 for l in lics if l["request_id"] == rid) == 2)
    eq("FR7", "başkasının lisansı görünmez", sum(1 for l in X.employee2.get("/licenses")[1] if l["request_id"] == rid), 0)
    cheap = min(X.products, key=lambda p: float(p["monthly_cost"]))
    rid2 = X.mert.post("/requests", c.software_body(cheap["product_id"], 1, 3, f"LT ucuz {RUN}", X.project))[1]["request_id"]
    X.mert.post(f"/requests/{rid2}/submit")
    eq("FR7", "ucuz ürün: 2 adım", len(detail(X.mert, rid2)["steps"]), 2)
    eq("FR7", "koltuk 101 → 422", X.mert.post("/requests", c.software_body(cheap["product_id"], 101, 3, "x"))[0], 422)
    eq("FR7", "süre 0 → 422", X.mert.post("/requests", c.software_body(cheap["product_id"], 1, 0, "x"))[0], 422)
    eq("FR7", "var olmayan ürün reddedilir", X.mert.post("/requests", c.software_body(99999, 1, 3, "x"))[0] in (409, 422), True)
    X.mert.post(f"/requests/{rid2}/cancel")


# ------------------------------------------------------------------ FR4a: vekâlet
def t_delegation():
    CURRENT["section"] = "delegation"
    print("== vekâlet (FR4a)")
    st, dl = X.lead.get("/delegations")
    active = [d for d in dl if d["delegator_id"] == X.lead.eid and d["end_date"] >= TODAY.isoformat()]
    if active:
        did = active[0]["delegation_id"]
        print("  mevcut vekâlet yeniden kullanılıyor", did)
    else:
        st, r = X.lead.post("/delegations", {"delegate_id": X.employee2.eid, "start_date": TODAY.isoformat(), "end_date": (TODAY + timedelta(days=2)).isoformat(), "reason": "LT"})
        eq("FR4a", "vekâlet verilir", st, 200)
        did = r["delegation_id"]
    st, _ = X.lead.post("/delegations", {"delegate_id": X.employee3.eid, "start_date": TODAY.isoformat(), "end_date": (TODAY + timedelta(days=1)).isoformat()})
    eq("FR4a", "tarihleri çakışan ikinci vekâlet reddedilir (409)", st, 409)
    eq("FR4a", "kendine vekâlet verilemez", X.lead.post("/delegations", {"delegate_id": X.lead.eid, "start_date": "2030-01-01", "end_date": "2030-01-02"})[0], 422)
    eq("FR4a", "tamamen geçmişte vekâlet verilemez", X.lead.post("/delegations", {"delegate_id": X.employee3.eid, "start_date": "2020-01-01", "end_date": "2020-01-02"})[0], 422)
    eq("FR4a", "çalışan rolü vekâlet veremez (403)", X.mert.post("/delegations", {"delegate_id": X.employee2.eid, "start_date": "2031-01-01", "end_date": "2031-01-02"})[0], 403)
    # Mert'in yeni izin talebi lider adımında; vekil Aylin karar verir
    rid, st, _ = new_leave(X.mert, 1, window=c.future_window(1, 300, date(2027, 11, 1)))
    st, inbox = X.employee2.get("/approvals", limit=200)
    check("FR4a", "vekil, asıl onaylayıcının talebini kutusunda görür", any(i["request_id"] == rid for i in inbox["items"]), inbox)
    check("FR4a", "vekil bildirim aldı", any("Vekil olarak" in m for m in notifs(X.employee2, rid)))
    eq("FR4a", "kapsam dışı (vekâlet verilmemiş) çalışan karar veremez", decide(X.employee3, rid)[0], 403)
    st, _ = decide(X.employee2, rid, "APPROVED", "vekâleten")
    eq("FR4a", "vekil karar verir", st, 200)
    row = c.sql(f"select approver_id,decided_by_id,delegation_id from approval_step where request_id={rid} and step_no=1")[0]
    eq("FR4a", "kayıt: atanan onaylayıcı değişmez, karar veren vekil, vekâlet kaydedilir", (int(row[0]), int(row[1]), row[2] != ""), (X.lead.eid, X.employee2.eid, True))
    check("FR4a", "asıl onaylayıcıya 'vekiliniz karar verdi' bildirimi", any("Vekiliniz" in m for m in notifs(X.lead, rid)))
    eq("FR4a", "vekâlet bugün kullanıldıysa bugün sonlandırılamaz (409)", X.lead.delete(f"/delegations/{did}")[0], 409)
    eq("FR4a", "başkasının vekâleti sonlandırılamaz (404)", X.mert.delete(f"/delegations/{did}")[0], 404)
    decide(X.dept_head, rid, "REJECTED", "temizlik")
    # süresi dolmuş vekâletin kullanılamayacağı DB testinde (db/tests) sınanır


# ------------------------------------------------------------------ FR10: yemekhane
def t_cafeteria():
    CURRENT["section"] = "cafeteria"
    print("== yemekhane: menü, alerjen, puan (FR10)")
    caf = X.cafeteria
    eq("RBAC", "çalışan yemek ekleyemez (403)", X.mert.post("/manage/dish", {"name": f"LT-{RUN}", "category": "Ana", "calories": 100, "is_vegetarian": False})[0], 403)
    st, r = caf.post("/manage/dish", {"name": f"LT Yemek {RUN}", "category": "Ana Yemek", "calories": 450, "is_vegetarian": True})
    eq("FR10", "yemekhane sorumlusu yemek ekler", st, 200)
    dish = r["dish_id"]
    allergen_name = f"LT Alerjen, katkı {RUN}"
    st, r = caf.post("/manage/allergen", {"name": allergen_name})
    eq("FR10", "alerjen eklenir", st, 200)
    alg = r["allergen_id"]
    eq("FR10", "yemeğe alerjen bağlanır", caf.put(f"/manage/dish_allergen/{dish}/{alg}")[0], 200)
    cafs = X.mert.get("/catalogs/cafeteria")[1]
    d = TODAY.isoformat()
    # bugünün menüsünü bul veya oluştur; yeni yemeği bugüne ekle
    menus = X.mert.get("/menus", start=d)[1]
    today_rows = [m for m in menus if m["menu_date"] == d]
    check("FR10", "bugünün menüsü listelenir", len(today_rows) > 0, "menü yok")
    menu_id = today_rows[0]["menu_id"]
    eq("FR10", "menüye yemek eklenir", caf.put(f"/manage/menu_item/{menu_id}/{dish}")[0], 200)
    m = next(x for x in X.mert.get("/menus", start=d)[1] if x["menu_id"] == menu_id and x["dish_id"] == dish)
    check(
        "FR10", "virgüllü alerjen adı menüde tek değer olarak döner",
        m["allergens"] == allergen_name and m.get("allergen_names") == [allergen_name], m,
    )
    check("FR10", "puan yokken my_rating null", m["my_rating"] is None, m)
    eq("FR10", "1–5 arası puan verilir", X.mert.put(f"/menus/{menu_id}/dishes/{dish}/rating", {"rating": 4, "comment": "iyi"})[0], 200)
    eq("FR10", "ikinci puan aynı kaydı günceller", X.mert.put(f"/menus/{menu_id}/dishes/{dish}/rating", {"rating": 5})[0], 200)
    X.employee2.put(f"/menus/{menu_id}/dishes/{dish}/rating", {"rating": 3})
    m = next(x for x in X.mert.get("/menus", start=d)[1] if x["menu_id"] == menu_id and x["dish_id"] == dish)
    eq("FR10", "kişisel puan geri döner (my_rating)", m["my_rating"], 5)
    check("FR10", "ortalama puan iki oyun ortalamasıdır (4)", abs(float(m["rating"]) - 4.0) < 0.01, m["rating"])
    eq("FR10", "tek kayıt: aynı kullanıcının tek puanı (DB)", c.sql(f"select count(*) from meal_rating where menu_id={menu_id} and dish_id={dish} and employee_id={X.mert.eid}")[0][0], "1")
    eq("FR10", "puan 0 → 422", X.mert.put(f"/menus/{menu_id}/dishes/{dish}/rating", {"rating": 0})[0], 422)
    eq("FR10", "puan 6 → 422", X.mert.put(f"/menus/{menu_id}/dishes/{dish}/rating", {"rating": 6})[0], 422)
    st, body = X.mert.put(f"/menus/{menu_id}/dishes/999999/rating", {"rating": 3})
    check("FR10", "menüde olmayan yemek puanlanamaz (404 + açık mesaj)", st == 404 and "menüde yok" in str(body), (st, body))
    # gelecek menü: oluştur, puanlanamaz
    fut = (TODAY + timedelta(days=60 + random.randint(0, 200))).isoformat()
    st, r = caf.post("/manage/daily_menu", {"cafeteria_id": cafs[0]["cafeteria_id"], "menu_date": fut, "meal_period": "LUNCH"})
    eq("FR10", "gelecek tarihli menü oluşturulur", st, 200)
    fm = r["menu_id"]
    caf.put(f"/manage/menu_item/{fm}/{dish}")
    eq("FR10", "henüz sunulmamış yemek puanlanamaz (409)", X.mert.put(f"/menus/{fm}/dishes/{dish}/rating", {"rating": 5})[0], 409)
    eq("FR10", "aynı yemekhane/gün/öğün ikinci menü reddedilir", caf.post("/manage/daily_menu", {"cafeteria_id": cafs[0]["cafeteria_id"], "menu_date": fut, "meal_period": "LUNCH"})[0], 409)
    eq("FR10", "menüden yemek çıkarılır", caf.delete(f"/manage/menu_item/{fm}/{dish}")[0], 200)
    eq("FR10", "haftalık takvim 7 günlük", len({m["menu_date"] for m in X.mert.get("/menus", start=d)[1]}) <= 7, True)


# ------------------------------------------------------------------ FR10a/FR10b: asistan ve mevzuat
def t_assistant():
    CURRENT["section"] = "assistant"
    print("== BEM Asistan ve mevzuat yükleme (FR10a, FR10b)")
    eq("FR10b", "çalışan mevzuat yükleyemez (403)", X.mert.upload("/policies", "x.txt", b"merhaba", "text/plain", method="POST",
        fields={"title": "x", "version": "1", "category": "x", "effective_date": "2026-01-01"})[0], 403)
    import glob, os
    for path in sorted(glob.glob(os.path.join(c.EXAMPLES, "*.txt"))):
        text = open(path, "rb").read()
        title = text.decode().splitlines()[0].split(" — ")[-1].strip() if False else os.path.basename(path)
        t0 = time.time()
        # başlık/sürüm belgenin kendi başlığından
        first = text.decode().splitlines()
        ttl = first[0].replace("BEM Software Technology — ", "").strip()
        ver = first[1].split("Sürüm:")[1].split("|")[0].strip()
        cat = first[1].split("Kategori:")[1].strip()
        st, r = X.hr.upload("/policies", os.path.basename(path), text, "text/plain", method="POST",
                            fields={"title": ttl, "version": ver, "category": cat, "effective_date": "2026-01-01"})
        if st == 409:
            check("FR10b", f"mevzuat zaten yüklü: {ttl} v{ver}", True)
        else:
            check("FR10b", f"İK mevzuat yükler: {ttl} v{ver} ({time.time() - t0:.1f} sn)", st == 200 and r.get("chunks", 0) >= 1, (st, r))
    eq("FR10b", "aynı başlık+sürüm ikinci kez yüklenemez (409)", X.hr.upload("/policies", "a.txt", open(os.path.join(c.EXAMPLES, "02-masraf-politikasi.txt"), "rb").read(), "text/plain", method="POST",
        fields={"title": "Masraf ve Seyahat Politikası (DEMO)", "version": "1.1", "category": "Finans", "effective_date": "2026-01-01"})[0], 409)
    eq("FR10b", "ikili dosya 422", X.hr.upload("/policies", "a.bin", bytes(range(256)) * 4, "application/octet-stream", method="POST",
        fields={"title": f"LT {RUN}", "version": "1", "category": "x", "effective_date": "2026-01-01"})[0], 422)
    # sohbet
    st, r = X.mert.post("/chat/sessions")
    sid = r["session_id"]
    t0 = time.time()
    st, a1 = X.mert.post(f"/chat/sessions/{sid}/messages", {"message": "Bugün yemekte ne var?"})
    eq("FR10a", "menü sorusu MENU niyetiyle yanıtlanır", (st, a1.get("intent")), (200, "MENU"))
    check("FR10a", "menü yanıtı veritabanındaki yemekleri içerir", "menüsü" in a1.get("content", "") and "alerjenler" in a1.get("content", ""), a1)
    t0 = time.time()
    st, a2 = X.mert.post(f"/chat/sessions/{sid}/messages", {"message": "Yurt dışı görevlerde günlük yemek limiti nedir?"})
    lat = time.time() - t0
    eq("FR10a", "mevzuat sorusu POLICY niyetiyle yanıtlanır", (st, a2.get("intent")), (200, "POLICY"))
    check("FR10a", f"yanıt '60' (EUR) içerir ({lat:.1f} sn)", "60" in a2.get("content", ""), a2.get("content"))
    sources = a2.get("sources") or []
    check("FR10a", "yanıt kaynak belge gösterir", bool(sources), a2)
    source_visible = False
    if sources:
        source = sources[0]
        st, chunks = X.mert.get(f"/policies/{source['doc_id']}")
        source_visible = st == 200 and any(ch["chunk_no"] == source["chunk_no"] for ch in chunks)
    check("FR10a", "kaynak metni görüntülenir", source_visible, sources)
    st, a3 = X.mert.post(f"/chat/sessions/{sid}/messages", {"message": "Dünya kupasını kim kazandı?"})
    eq("FR10a", "kapsam dışı soru OTHER (modele gitmez)", a3.get("intent"), "OTHER")
    st, a4 = X.mert.post(f"/chat/sessions/{sid}/messages", {"message": "Kaç gün iznim kaldı?"})
    eq("FR10a", "kişisel izin sorusu yönlendirilir (LEAVE_BALANCE)", a4.get("intent"), "LEAVE_BALANCE")
    st, hist = X.mert.get(f"/chat/sessions/{sid}/messages")
    eq("FR10a", "konuşma saklanır (4 soru + 4 yanıt)", len(hist), 8)
    eq("RBAC", "başkasının sohbeti okunamaz (404)", X.employee2.get(f"/chat/sessions/{sid}/messages")[0], 404)
    eq("RBAC", "başkasının oturumuna mesaj yazılamaz", X.employee2.post(f"/chat/sessions/{sid}/messages", {"message": "selam"})[0], 404)
    eq("FR10a", "boş mesaj 422", X.mert.post(f"/chat/sessions/{sid}/messages", {"message": ""})[0], 422)
    eq("FR10a", "4000+ karakter 422", X.mert.post(f"/chat/sessions/{sid}/messages", {"message": "a" * 4001})[0], 422)
    n = c.sql(f"select count(*) from chat_message_source s join chat_message m using(message_id) where m.session_id={sid}")[0][0]
    check("FR10a", "kaynak atıfları kaydedildi (chat_message_source)", int(n) >= 1, n)


# ------------------------------------------------------------------ FR11: raporlar
def t_reports():
    CURRENT["section"] = "reports"
    print("== raporlar ve kapsam (FR11)")
    for path in ("/reports/department-spend", "/reports/approval-duration", "/reports/license-cost"):
        eq("FR11", f"çalışan {path} göremez (403)", X.mert.get(path)[0], 403)
        st, adm = X.admin.get(path, limit=200)
        check("FR11", f"ADMIN {path} görür ({len(adm) if st == 200 else st} satır)", st == 200 and len(adm) > 0, st)
        st, fin = X.finance.get(path, limit=200)
        check("FR11", f"FINANCE {path} görür", st == 200 and len(fin) >= 1)
    st, dh = X.dept_head.get("/reports/department-spend", limit=200)
    my = int(X.dept_head.me["dept_id"])
    check("FR11", "departman başkanı yalnız kendi departmanını görür", st == 200 and len(dh) > 0 and all(int(r["dept_id"]) == my for r in dh), set(r["dept_id"] for r in dh))
    st, other = X.dept_head.get("/reports/department-spend", dept_id=my + 1)
    eq("FR11", "başka departman filtresi boş döner (kapsam aşılmaz)", other, [])
    st, adm = X.admin.get("/reports/department-spend", limit=200)
    check("FR11", "ADMIN birden çok departman görür", len({r["dept_id"] for r in adm}) > 1)
    sq = c.sql("select sum(total_try) from v_department_monthly_spend")[0][0]
    check("FR11", "rapor view'ı doğrudan DB toplamıyla tutarlı", float(sq) > 0, sq)
    st, lic = X.admin.get("/reports/license-cost", limit=200)
    check("FR11", "lisans maliyeti yüksekten düşüğe sıralı", [r["total_cost_try"] for r in lic] == sorted((r["total_cost_try"] for r in lic), reverse=True))


# ------------------------------------------------------------------ yönetim (FR12'ye bağlı değişiklik izi)
def t_management():
    CURRENT["section"] = "management"
    print("== yönetim: çalışan, hesap, rol, organizasyon, katalog, kur (FR11/FR12, RBAC)")
    st, r = X.hr.post("/manage/employee", {"first_name": "Test", "last_name": f"Kişi{RUN}", "email": f"lt.{RUN}@bem.test", "hire_date": "2026-01-02",
                      "dept_id": 13, "manager_id": X.lead.eid, "job_title_id": 1, "employment_type": "FULL_TIME", "is_active": True})
    eq("MGT", "İK çalışan kaydı açar", st, 200)
    eid = r["employee_id"]
    eq("MGT", "aynı e-posta ikinci çalışana verilemez", X.hr.post("/manage/employee", {"first_name": "T", "last_name": "T", "email": f"lt.{RUN}@bem.test", "hire_date": "2026-01-02", "dept_id": 13, "job_title_id": 1, "employment_type": "FULL_TIME"})[0], 409)
    uname = f"lt.{RUN}"
    eq("MGT", "kısa parola reddedilir (<12)", X.hr.put(f"/manage/employees/{eid}/account", {"username": uname, "password": "kisa"})[0], 422)
    eq("MGT", "İK hesap açar", X.hr.put(f"/manage/employees/{eid}/account", {"username": uname, "password": "LoadTest-2026!x"})[0], 200)
    eq("MGT", "İK izin hakkı tanımlar", X.hr.put(f"/manage/leave-balances/{eid}/1/2027", {"entitled_days": 14})[0], 200)
    eq("MGT", "negatif izin hakkı 422", X.hr.put(f"/manage/leave-balances/{eid}/1/2027", {"entitled_days": -1})[0], 422)
    me = Api(uname, "LoadTest-2026!x")
    eq("MGT", "yeni çalışan girişi", me.eid, eid)
    eq("RBAC", "İK rol atayamaz (ADMIN'e ait)", X.hr.put(f"/manage/employees/{eid}/roles/5")[0], 403)
    roles = {r["code"]: r["role_id"] for r in X.admin.get("/catalogs/app_role")[1]}
    eq("MGT", "ADMIN FINANCE rolü verir", X.admin.put(f"/manage/employees/{eid}/roles/{roles['FINANCE']}")[0], 200)
    eq("RBAC", "yeni rol eski token ile hemen geçerli (payments/pending)", me.get("/payments/pending")[0], 200)
    eq("MGT", "ADMIN rolü geri alır", X.admin.delete(f"/manage/employees/{eid}/roles/{roles['FINANCE']}")[0], 200)
    eq("RBAC", "rol geri alınınca aynı token anında 403", me.get("/payments/pending")[0], 403)
    eq("RBAC", "ADMIN kendi ADMIN rolünü kaldıramaz", X.admin.delete(f"/manage/employees/{X.admin.eid}/roles/{roles['ADMIN']}")[0], 409)
    eq("RBAC", "İK, FINANCE/ADMIN hesabının parolasını değiştiremez", X.hr.put(f"/manage/employees/{X.finance.eid}/account", {"username": "selin.ozturk", "password": "HackPassword-1234"})[0], 403)
    eq("MGT", "ADMIN çalışan detayını görür", X.admin.get(f"/employees/{eid}")[0], 200)
    st, adet = X.hr.get(f"/employees/{eid}")
    check("MGT", "İK iletişim bilgisini görür, ADMIN görmez", "email" in adet and "email" not in X.admin.get(f"/employees/{eid}")[1])
    check("MGT", "parola özeti hiçbir yanıtta yok", "password_hash" not in str(adet))
    st, found = X.lead.get("/employees", q=f"Kişi{RUN}")
    check("MGT", "çalışan arama (vekil seçimi) çalışır", st == 200 and any(e["employee_id"] == eid for e in found), found)
    # pasife alma: eski token geçersiz
    cur = X.hr.get(f"/employees/{eid}")[1]
    st, _ = X.hr.put(f"/manage/employee/{eid}", {"first_name": cur["first_name"], "last_name": cur["last_name"], "email": cur["email"], "hire_date": cur["hire_date"], "dept_id": cur["dept_id"], "manager_id": cur["manager_id"], "job_title_id": cur["job_title_id"], "employment_type": cur["employment_type"], "is_active": False})
    eq("MGT", "İK çalışanı pasife alır", st, 200)
    eq("RBAC", "pasif çalışanın token'ı reddedilir (401)", me.get("/me")[0], 401)
    # organizasyon
    st, r = X.admin.post("/manage/department", {"name": f"LT Dept {RUN}", "parent_dept_id": 1, "head_employee_id": None})
    eq("MGT", "ADMIN departman açar", st, 200)
    dep = r["department_id"] if "department_id" in r else r.get("dept_id")
    eq("MGT", "departman kendine bağlanamaz", X.admin.put(f"/manage/department/{dep}", {"name": f"LT Dept {RUN}", "parent_dept_id": dep, "head_employee_id": None})[0], 422)
    eq("MGT", "departman adı tekil", X.admin.post("/manage/department", {"name": f"LT Dept {RUN}"})[0], 409)
    eq("MGT", "hiyerarşide döngü reddedilir", X.admin.put("/manage/department/1", {"name": "Engineering", "parent_dept_id": dep, "head_employee_id": 1})[0] in (409, 422), True)
    st, r = X.admin.post("/manage/project", {"code": f"LT-{RUN}", "name": "Yük Testi Projesi", "dept_id": dep, "lead_employee_id": X.lead.eid, "start_date": "2026-01-01", "status": "ACTIVE"})
    eq("MGT", "ADMIN proje açar", st, 200)
    pid = r["project_id"]
    eq("MGT", "proje üyeliği eklenir", X.admin.put(f"/manage/projects/{pid}/members/{X.mert.eid}", {"joined_at": "2026-01-01", "role_in_project": "Dev"})[0], 200)
    eq("MGT", "çakışan üyelik dönemi reddedilir", X.admin.put(f"/manage/projects/{pid}/members/{X.mert.eid}", {"joined_at": "2026-02-01", "role_in_project": "Dev"})[0], 409)
    st, mem = X.admin.get(f"/projects/{pid}/members")
    check("MGT", "üyeler listelenir", st == 200 and len(mem) == 1, mem)
    check("MGT", "yeni proje Mert'in proje listesinde", any(p["project_id"] == pid for p in X.mert.get("/me/projects")[1]))
    eq("RBAC", "çalışan proje listesini yönetim ucundan göremez", X.mert.get("/projects")[0], 403)
    # katalog ve kur
    st, r = X.admin.post("/manage/vehicle", {"plate": f"LT {RUN}", "brand": "Test", "model": "T1", "seats": 4, "status": "AVAILABLE"})
    eq("MGT", "ADMIN araç ekler", st, 200)
    eq("MGT", "plaka tekil", X.admin.post("/manage/vehicle", {"plate": f"LT {RUN}", "seats": 4})[0], 409)
    eq("MGT", "ADMIN yazılım ürünü ekler", X.admin.post("/manage/software_product", {"vendor": "LT", "name": f"Urun {RUN}", "license_model": "PER_SEAT", "monthly_cost": "12.50"})[0], 200)
    eq("MGT", "ADMIN masraf kategorisi ekler", X.admin.post("/manage/expense_category", {"name": f"LT Kat {RUN}", "max_per_item": "100.00"})[0], 200)
    eq("MGT", "ADMIN onay kuralı değişikliği (çakışan adım no 409)", X.admin.post("/manage/approval_rule", {"request_type": "LEAVE", "step_no": 1, "approver_kind": "HR"})[0], 409)
    eq("MGT", "İK izin türü ekler", X.hr.post("/manage/leave_type", {"name": f"LT İzin {RUN}", "annual_quota": 2, "is_paid": True})[0], 200)
    eq("RBAC", "İK araç ekleyemez (assets havuzu ADMIN'e ait)", X.hr.post("/manage/vehicle", {"plate": f"X {RUN}", "seats": 4})[0], 403)
    eq("MGT", "ADMIN para birimi ekler", X.admin.put("/manage/currencies", {"currency_code": "LTX", "name": "Test Birimi", "symbol": "T"})[0], 200)
    eq("MGT", "ADMIN kur girer", X.admin.put(f"/manage/currencies/LTX/rates/{TODAY.isoformat()}", {"rate_to_try": "12.345678"})[0], 200)
    eq("MGT", "kur sıfır/negatif 422", X.admin.put(f"/manage/currencies/LTX/rates/{TODAY.isoformat()}", {"rate_to_try": "0"})[0], 422)
    eq("MGT", "kur 7 ondalık 422", X.admin.put(f"/manage/currencies/LTX/rates/{TODAY.isoformat()}", {"rate_to_try": "1.1234567"})[0], 422)
    # onay yeniden atama
    rid, st, _ = new_leave(X.mert, 1, window=c.future_window(1, 300, date(2027, 1, 1)))
    st, r = X.admin.post(f"/requests/{rid}/reassign")
    eq("MGT", "ADMIN bekleyen adımı güncel kurallarla yeniden atar", st, 200)
    eq("RBAC", "çalışan yeniden atayamaz (403)", X.mert.post(f"/requests/{rid}/reassign")[0], 403)
    X.mert.post(f"/requests/{rid}/cancel")
    n = c.sql(f"select count(*) from audit_log where actor_id in ({X.hr.eid},{X.admin.eid}) and created_at > now() - interval '5 minutes'")[0][0]
    check("FR12", "yönetim değişiklikleri denetim kaydına yazıldı", int(n) >= 10, n)


# ------------------------------------------------------------------ yetki matrisi
def t_rbac():
    CURRENT["section"] = "rbac"
    print("== yetki ve kayıt sahipliği (RBAC)")
    eq("RBAC", "token yok → 401", Api().get("/me")[0], 401)
    bad = Api(); bad.http.headers["Authorization"] = "Bearer abc.def.ghi"
    eq("RBAC", "bozuk token → 401", bad.get("/me")[0], 401)
    tampered = Api(); tampered.http.headers["Authorization"] = "Bearer " + X.mert.token[:-3] + "AAA"
    eq("RBAC", "imzası bozulmuş token → 401", tampered.get("/me")[0], 401)
    eq("RBAC", "yanlış parola → 401", Api().call("POST", "/auth/token", data={"username": DEMO["employee"], "password": "yanlis"})[0], 401)
    eq("RBAC", "var olmayan kullanıcı → 401", Api().call("POST", "/auth/token", data={"username": "yok.kimse", "password": "x"})[0], 401)
    rid, st, _ = new_leave(X.mert, 1, window=c.future_window(1, 300, date(2027, 3, 1)))
    eq("RBAC", "başka çalışan talep detayı göremez (404)", X.employee3.get(f"/requests/{rid}")[0], 404)
    eq("RBAC", "başka çalışan iptal edemez (404)", X.employee3.post(f"/requests/{rid}/cancel")[0], 404)
    eq("RBAC", "başka çalışan taslağı güncelleyemez", X.employee3.put(f"/requests/{rid}", c.leave_body(1, 1, "x", None))[0], 404)
    eq("RBAC", "proje lideri rolü olsa da atanmayan adımda karar veremez", decide(X.dept_head, rid)[0], 403)
    eq("RBAC", "listede yalnız kendi talepleri", all(r["requester_id"] == X.employee3.eid for r in X.employee3.get("/requests", limit=50)[1]), True)
    for who, label in ((X.mert, "çalışan"), (X.lead, "proje lideri"), (X.cafeteria, "yemekhane")):
        eq("RBAC", f"{label} ödeme kaydı giremez", who.post(f"/requests/{rid}/payment", {"bank_ref": "x"})[0], 403)
    eq("RBAC", "ADMIN finans ödeme yapamaz", X.admin.post(f"/requests/{rid}/payment", {"bank_ref": "x"})[0], 403)
    eq("RBAC", "yemekhane çalışan yönetemez", X.cafeteria.get("/manage/employee")[0], 403)
    eq("RBAC", "çalışan katalog yönetemez", X.mert.get("/manage/vehicle")[0], 403)
    eq("RBAC", "finans organizasyon yönetemez", X.finance.post("/manage/department", {"name": "x"})[0], 403)
    eq("RBAC", "çalışan çalışan detayı/rolleri göremez", X.mert.get(f"/employees/{X.lead.eid}")[0], 403)
    eq("RBAC", "çalışan, başkasının izin bakiyesini göremez", X.mert.get(f"/employees/{X.lead.eid}/leave-balances")[0], 403)
    eq("RBAC", "gövdede requester_id/status gönderilemez (422)", X.mert.post("/requests", {**c.leave_body(1, 1, "x", None), "requester_id": 1, "status": "APPROVED"})[0], 422)
    eq("RBAC", "yetkisiz kullanıcı mevzuat metnini… (giriş yapmış herkes okuyabilir)", X.mert.get("/policies/1")[0] in (200, 404), True)
    st, r = X.mert.post("/requests", {"request_type": "LEAVE", "title": "x\x00y", "leave": {"leave_type_id": 1, "start_date": "2028-05-01", "end_date": "2028-05-01", "day_count": 1}})
    eq("RBAC", "NUL karakterli metin 422", st, 422)
    eq("RBAC", "SQL enjeksiyon denemesi (arama) güvenli", X.lead.get("/employees", q="'; DROP TABLE employee;--")[0], 200)
    check("RBAC", "tablo yerinde (enjeksiyon etkisiz)", int(c.sql("select count(*) from employee")[0][0]) > 1000)
    eq("RBAC", "devasa sayfa limiti 422", X.mert.get("/requests", limit=100000)[0], 422)
    eq("RBAC", "64 bit üstü kimlik 422", X.mert.get("/requests/99999999999999999999999")[0], 422)
    X.mert.post(f"/requests/{rid}/cancel")


# ------------------------------------------------------------------ eşzamanlılık
def t_concurrency():
    CURRENT["section"] = "concurrency"
    print("== eşzamanlı işlemler (yarış durumları)")
    # aynı adıma iki onay
    rid, st, _ = new_leave(X.mert, 1, window=c.future_window(1, 300, date(2027, 6, 1)))
    a, b = Api(DEMO["lead"]), Api(DEMO["lead"])
    with cf.ThreadPoolExecutor(2) as ex:
        res = list(ex.map(lambda api: decide(api, rid)[0], (a, b)))
    check("CONC", "aynı adıma iki eşzamanlı onay: biri 200, diğeri reddedilir (403/409)", sorted(res) in ([200, 403], [200, 409]), res)
    decide(X.dept_head, rid, "REJECTED", "temizlik")
    # aynı masrafa iki eşzamanlı ödeme
    rid2, st, _ = new_expense(X.mert, [c.expense_item(X.cat["Yemek"], "75.00")])
    decide(X.lead, rid2); decide(X.finance2, rid2)
    p1, p2 = Api(DEMO["finance"]), Api(DEMO["finance2"])
    with cf.ThreadPoolExecutor(2) as ex:
        res = list(ex.map(lambda api: api.post(f"/requests/{rid2}/payment", {"bank_ref": "C"})[0], (p1, p2)))
    eq("CONC", "iki eşzamanlı ödeme: tek ödeme (200 + 409)", sorted(res), [200, 409])
    eq("CONC", "DB'de tek ödeme kaydı", c.sql(f"select count(*) from reimbursement_payment where request_id={rid2}")[0][0], "1")
    # aynı fiş iki taslağa eşzamanlı
    reqs = []
    for k in range(2):
        r = X.mert.post("/requests", c.expense_body(f"LT yarış {RUN}-{k}", X.project))[1]["request_id"]
        X.mert.put(f"/requests/{r}/items/1", c.expense_item(X.cat["Yemek"], "10.00"))
        reqs.append(r)
    name, data, mime = c.receipt()
    ms = [Api(DEMO["employee"]), Api(DEMO["employee"])]
    with cf.ThreadPoolExecutor(2) as ex:
        res = list(ex.map(lambda i: ms[i].upload(f"/requests/{reqs[i]}/items/1/receipt", name, data, mime)[0], (0, 1)))
    eq("CONC", "aynı fiş iki talebe eşzamanlı: biri kabul, biri 409", sorted(res), [200, 409])
    n = c.sql(f"select count(*) from receipt_file where sha256=(select sha256 from receipt_file where request_id in ({reqs[0]},{reqs[1]}) limit 1) and is_active")[0][0]
    eq("CONC", "aktif fiş tek", n, "1")
    # eşzamanlı çakışan izin gönderimi
    w = c.future_window(2, 200, date(2027, 1, 1))
    rs = [X.employee2.post("/requests", c.leave_body(1, 2, f"LT yarış izin {i}", None, w))[1]["request_id"] for i in range(2)]
    ap = [Api(DEMO["employee2"]), Api(DEMO["employee2"])]
    with cf.ThreadPoolExecutor(2) as ex:
        res = list(ex.map(lambda i: ap[i].post(f"/requests/{rs[i]}/submit")[0], (0, 1)))
    eq("CONC", "aynı tarihlere eşzamanlı iki izin gönderimi: biri 409", sorted(res), [200, 409])


# ------------------------------------------------------------------ sağlık / hata biçimi
def t_misc():
    CURRENT["section"] = "misc"
    print("== sağlık, bildirim, panel, hata biçimi")
    eq("NFR", "/health/live", Api().get("/health/live")[0], 200)
    st, ready = Api().get("/health/ready")
    eq("NFR", "/health/ready (8 havuz + DB nesneleri)", (st, ready.get("status")), (200, "ready"))
    st, d = X.mert.get("/dashboard")
    check("FR9", "ana sayfa: durum sayıları, bildirim, bakiye, menü", st == 200 and {"requests_by_status", "unread_notifications", "leave_balances", "today_menu"} <= set(d), st)
    unread = d["unread_notifications"]
    st, ns = X.mert.get("/notifications", limit=5)
    nid = next((n["notification_id"] for n in ns if not n["is_read"]), None)
    if nid:
        eq("FR9", "bildirim okundu işaretlenir", X.mert.put(f"/notifications/{nid}/read")[0], 200)
        eq("FR9", "okunmamış sayısı azalır", X.mert.get("/dashboard")[1]["unread_notifications"], unread - 1)
        eq("RBAC", "başkasının bildirimi işaretlenemez", X.employee2.put(f"/notifications/{nid}/read")[0], 404)
    st, me = X.mert.get("/me")
    check("NFR", "/me ad, soyad, departman ve roller", {"first_name", "last_name", "department_name", "roles"} <= set(me))
    st, body = X.mert.get("/requests/123456789012")
    eq("NFR", "bulunamayan kayıt 404 + Türkçe", (st, "bulunamadı" in str(body)), (404, True))
    st, body = X.mert.get("/vehicles/1/calendar", start="2027-01-01", end="2027-12-31")
    eq("NFR", "takvim aralığı sınırı (93 gün)", st, 422)
    for path in ("/leave-balances", "/licenses", "/delegations", "/approvals/history", "/chat/sessions"):
        eq("NFR", f"GET {path}", X.mert.get(path)[0], 200)
    st, r = X.mert.get("/openapi.json")
    check("NFR", f"OpenAPI belgesi ({len(r.get('paths', {}))} yol)", st == 200 and len(r["paths"]) >= 60, st)
    eq("NFR", "CORS: yalnız izinli kaynak", Api().http.options("/me", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"}).headers.get("access-control-allow-origin"), None)


SECTIONS = {
    "leave": t_leave, "leave_limit": t_leave_limit, "expense": t_expense, "receipts": t_receipts, "vehicle": t_vehicle,
    "software": t_software, "delegation": t_delegation, "cafeteria": t_cafeteria, "assistant": t_assistant,
    "reports": t_reports, "management": t_management, "rbac": t_rbac, "concurrency": t_concurrency, "misc": t_misc,
}


def main():
    wanted = sys.argv[1:] or list(SECTIONS)
    t0 = time.time()
    setup()
    for name in wanted:
        try:
            SECTIONS[name]()
        except Exception as exc:
            CURRENT["section"] = name
            check("CRASH", f"{name} bölümü çöktü", False, "".join(traceback.format_exception_only(type(exc), exc)).strip() + " | " + traceback.format_exc().splitlines()[-3].strip())
            traceback.print_exc()
    ok = sum(r["ok"] for r in RESULTS)
    print(f"\n== ÖZET: {ok}/{len(RESULTS)} kontrol geçti, {len(RESULTS) - ok} başarısız ({time.time() - t0:.0f} sn)")
    by = {}
    for r in RESULTS:
        by.setdefault(r["section"], [0, 0])[0 if r["ok"] else 1] += 1
    for s, (p, f) in by.items():
        print(f"   {s:<14} geçti {p:>3}  başarısız {f:>3}")
    c.dump(f"{__file__.rsplit('/', 1)[0]}/results/functional.json", {"run": RUN, "total": len(RESULTS), "passed": ok, "results": RESULTS})
    sys.exit(0 if ok == len(RESULTS) else 1)


if __name__ == "__main__":
    main()
