"""Rol karışımlı yük simülatörü (asyncio + httpx). Basamaklı eşzamanlı sanal kullanıcı (SK) sayısıyla çalışır.

    backend/.venv/bin/python loadtest/load.py                 # 10, 50, 100, 200, 400 SK; basamak başına 60 sn
    backend/.venv/bin/python loadtest/load.py 50 100 --secs 30
    backend/.venv/bin/python loadtest/load.py 100 --secs 600 --tag ajanlarla    # uzun aşama (ajan testi sırasında arka plan yükü)

Sanal kullanıcı türleri (hepsi gerçek hesapla giriş yapar, tüm iş akışları uçtan uca yürür):
  çalışan   %~85  gezinme, izin/masraf(+fiş)/araç/yazılım talebi, yemek puanı, bildirim, asistan, iptal
  onaylayıcı %~10 gelen kutusu → ayrıntı → karar (lider, başkan, yönetici; ADMIN/FINANCE rol adımları dahil)
  finans    %~2   ödeme bekleyenler → ödeme
  yönetim   %~3   rapor, arama, katalog, yemekhane yönetimi (ADMIN, İK, yemekhane, başkan dönüşümlü)

İş çakışmaları (409: izin çakışması, bakiye −5, araç dolu, yinelenen fiş) hata sayılmaz; 5xx, zaman aşımı ve beklenmeyen 4xx hatadır.
"""
import argparse
import asyncio
import collections
import random
import re
import statistics
import subprocess
import sys
import threading
import time
from datetime import date, datetime, timedelta

import httpx

import common as c

BASE = c.BASE
PASSWORD = c.PASSWORD
RESULTS_DIR = __file__.rsplit("/", 1)[0] + "/results"

# ---------------------------------------------------------------- ölçüm
REC: list[tuple[float, str, int, float]] = []       # (zaman, grup, durum, ms)
BIZ: collections.Counter = collections.Counter()    # iş sayaçları
ERRS: list[dict] = []                                # beklenmeyen hata örnekleri
EXPECTED_BIZ = {409}                                 # iş kuralı reddi


def norm_path(path: str) -> str:
    return re.sub(r"/\d+", "/{id}", path.split("?")[0])


class VU:
    """Tek kullanıcı oturumu: token + ölçümlü istekler."""
    def __init__(self, client: httpx.AsyncClient, username: str, token: str, eid: int):
        self.cl, self.username, self.token, self.eid = client, username, token, eid
        self.h = {"Authorization": f"Bearer {token}"}
        self.mine: list[int] = []

    async def r(self, method, path, *, json=None, files=None, data=None, params=None, expect=(200, 201), group=None):
        g = group or f"{method} {norm_path(path)}"
        t = time.perf_counter()
        try:
            resp = await self.cl.request(method, path, headers=self.h, json=json, files=files, data=data, params=params)
            st = resp.status_code
        except Exception as exc:  # zaman aşımı, bağlantı kopması
            ms = (time.perf_counter() - t) * 1000
            REC.append((time.time(), g, -1, ms))
            ERRS.append({"group": g, "status": type(exc).__name__, "who": self.username, "body": str(exc)[:120]})
            return -1, None
        ms = (time.perf_counter() - t) * 1000
        REC.append((time.time(), g, st, ms))
        try:
            body = resp.json()
        except Exception:
            body = None
        if st not in expect and not (st in EXPECTED_BIZ and method in ("POST", "PUT")):
            ERRS.append({"group": g, "status": st, "who": self.username, "body": (resp.text or "")[:160]})
        return st, body


async def think(mean=1.0):
    await asyncio.sleep(random.expovariate(1.0 / mean))


# ---------------------------------------------------------------- ortak katalog
class Cat:
    categories: list[dict]; products: list[dict]; vehicles: list[int]; leave_types: list[int]; menu_cache: list[dict]


async def load_catalogs(vu: VU):
    Cat.categories = (await vu.r("GET", "/catalogs/expense_category"))[1]
    Cat.products = (await vu.r("GET", "/catalogs/software_product"))[1]
    Cat.vehicles = [v["vehicle_id"] for v in (await vu.r("GET", "/catalogs/vehicle"))[1] if v["status"] == "AVAILABLE"]
    Cat.leave_types = [1, 2]
    start = date.today().isoformat()
    Cat.menu_cache = [m for m in (await vu.r("GET", "/menus", params={"start": start}))[1] if m["menu_date"] <= start]


# ---------------------------------------------------------------- çalışan eylemleri
async def act_browse(vu: VU):
    pick = random.random()
    if pick < 0.30:
        await vu.r("GET", "/dashboard")
    elif pick < 0.50:
        st, rows = await vu.r("GET", "/requests", params={"limit": 26})
        if rows:
            await think(0.5)
            await vu.r("GET", f"/requests/{random.choice(rows)['request_id']}")
    elif pick < 0.62:
        await vu.r("GET", "/notifications", params={"limit": 20})
    elif pick < 0.74:
        await vu.r("GET", "/menus", params={"start": date.today().isoformat()})
    elif pick < 0.82:
        await vu.r("GET", "/leave-balances")
    elif pick < 0.88:
        await vu.r("GET", "/licenses")
    elif pick < 0.94:
        v = random.choice(Cat.vehicles)
        d = date.today()
        await vu.r("GET", f"/vehicles/{v}/calendar", params={"start": d.isoformat(), "end": (d + timedelta(days=6)).isoformat()})
    else:
        await vu.r("GET", "/me/projects")


async def act_leave(vu: VU):
    days = random.choice([1, 1, 2, 3])
    for _ in range(3):
        s, e = c.future_window(days, 360, date(2027, 1, 4))
        body = c.leave_body(random.choice(Cat.leave_types), days, "YT izin", None, (s, e))
        st, r = await vu.r("POST", "/requests", json=body)
        if st != 201:
            return
        rid = r["request_id"]
        st, r = await vu.r("POST", f"/requests/{rid}/submit")
        if st == 200:
            BIZ["izin_gonderildi"] += 1
            vu.mine.append(rid)
            return
        await vu.r("POST", f"/requests/{rid}/cancel", expect=(200, 409, 404))  # çakışan/bakiyesiz taslağı temizle
    BIZ["izin_gonderilemedi"] += 1


async def act_expense(vu: VU):
    st, r = await vu.r("POST", "/requests", json=c.expense_body("YT masraf", None))
    if st != 201:
        return
    rid = r["request_id"]
    for i in range(1, random.choice([1, 2, 2, 3]) + 1):
        cur = random.choices(["TRY", "EUR", "USD"], [8, 1, 1])[0]
        item = c.expense_item(random.choice(Cat.categories)["category_id"], f"{random.randint(20, 900)}.{random.randint(0, 99):02d}", cur,
                              (date.today() - timedelta(days=random.randint(1, 25))).isoformat())
        st, _ = await vu.r("PUT", f"/requests/{rid}/items/{i}", json=item, group="PUT /requests/{id}/items/{n}")
        if st != 200:
            return
        name, data, mime = c.receipt(random.choice(["jpg", "jpg", "png", "pdf"]))
        st, _ = await vu.r("PUT", f"/requests/{rid}/items/{i}/receipt", files={"file": (name, data, mime)}, group="PUT /requests/{id}/items/{n}/receipt")
        if st != 200:
            return
    st, _ = await vu.r("POST", f"/requests/{rid}/submit")
    if st == 200:
        BIZ["masraf_gonderildi"] += 1
        vu.mine.append(rid)


async def act_vehicle(vu: VU):
    st, r = await vu.r("POST", "/requests", json=c.vehicle_body("YT araç", None, random.choice([2, 3, 5, 8]), random.randint(5, 700)))
    if st == 201:
        st, _ = await vu.r("POST", f"/requests/{r['request_id']}/submit")
        if st == 200:
            BIZ["arac_gonderildi"] += 1
            vu.mine.append(r["request_id"])


async def act_software(vu: VU):
    p = random.choice(Cat.products)
    st, r = await vu.r("POST", "/requests", json=c.software_body(p["product_id"], random.choice([1, 1, 2, 3]), random.choice([3, 6, 12]), "YT yazılım", None))
    if st == 201:
        st, _ = await vu.r("POST", f"/requests/{r['request_id']}/submit")
        if st == 200:
            BIZ["yazilim_gonderildi"] += 1
            vu.mine.append(r["request_id"])


async def act_rate(vu: VU):
    st, rows = await vu.r("GET", "/menus", params={"start": date.today().isoformat()})
    rows = [m for m in (rows or []) if m["menu_date"] <= date.today().isoformat()]
    if rows:
        m = random.choice(rows)
        st, _ = await vu.r("PUT", f"/menus/{m['menu_id']}/dishes/{m['dish_id']}/rating", json={"rating": random.randint(1, 5)}, group="PUT /menus/{id}/dishes/{id}/rating")
        if st == 200:
            BIZ["yemek_puani"] += 1


async def act_notif(vu: VU):
    st, rows = await vu.r("GET", "/notifications", params={"limit": 20})
    unread = [n for n in (rows or []) if not n["is_read"]]
    if unread:
        await vu.r("PUT", f"/notifications/{random.choice(unread)['notification_id']}/read", group="PUT /notifications/{id}/read")


async def act_chat(vu: VU):
    st, r = await vu.r("POST", "/chat/sessions")
    if st != 200:
        return
    q = "Bugün yemekte ne var?" if random.random() < 0.85 else "Yurt dışı yemek limiti nedir?"
    st, a = await vu.r("POST", f"/chat/sessions/{r['session_id']}/messages", json={"message": q}, group="POST /chat/messages (" + ("menü" if "yemekte" in q else "mevzuat/AI") + ")")
    if st == 200:
        BIZ["asistan_menu" if "yemekte" in q else "asistan_ai"] += 1
        if a and "yoğun" in a.get("content", ""):
            BIZ["asistan_yogun_yaniti"] += 1


async def act_cancel(vu: VU):
    if vu.mine:
        rid = vu.mine.pop(random.randrange(len(vu.mine)))
        st, _ = await vu.r("POST", f"/requests/{rid}/cancel", expect=(200, 409), group="POST /requests/{id}/cancel")
        if st == 200:
            BIZ["iptal"] += 1


EMP_ACTIONS = [(act_browse, 30), (act_leave, 16), (act_expense, 16), (act_vehicle, 5), (act_software, 7), (act_rate, 8),
               (act_notif, 6), (act_chat, 6), (act_cancel, 6)]


async def employee_loop(vu: VU, deadline: float):
    acts, w = zip(*EMP_ACTIONS)
    while time.time() < deadline:
        await random.choices(acts, w)[0](vu)
        await think(1.0)


# ---------------------------------------------------------------- onaylayıcı / finans / yönetim
async def approver_loop(vus: list[VU], deadline: float):
    i = 0
    while time.time() < deadline:
        vu = vus[i % len(vus)]
        i += 1
        st, inbox = await vu.r("GET", "/approvals", params={"limit": 25})
        items = (inbox or {}).get("items", []) if st == 200 else []
        for it in items[:6]:
            if time.time() >= deadline:
                return
            st, d = await vu.r("GET", f"/requests/{it['request_id']}", group="GET /requests/{id} (onay ayrıntısı)")
            if st != 200 or not d:
                continue
            await think(0.3)
            roll = random.random()
            decision = "APPROVED" if roll < 0.93 else ("REJECTED" if roll < 0.97 else "REVISE")
            veh = None
            last = not any(s["status"] == "WAITING" for s in d["steps"])
            if d["request_type"] == "VEHICLE" and decision == "APPROVED" and last:
                free = d.get("context", {}).get("free_vehicle_ids") or Cat.vehicles
                veh = random.choice(free) if free else None
            st, _ = await vu.r("POST", f"/requests/{it['request_id']}/decision", json={"decision": decision, "comment": "yük testi" if decision != "APPROVED" else None, "vehicle_id": veh},
                               expect=(200,), group="POST /requests/{id}/decision")
            if st == 200:
                BIZ["karar_" + decision.lower()] += 1
            elif st == 409:
                BIZ["karar_is_kurali_reddi"] += 1
        if not items:
            await think(1.5)
        else:
            await think(0.3)


async def finance_loop(vu: VU, deadline: float):
    while time.time() < deadline:
        st, rows = await vu.r("GET", "/payments/pending", params={"limit": 10})
        for row in (rows or [])[:3]:
            await vu.r("GET", f"/requests/{row['request_id']}", group="GET /requests/{id} (ödeme ayrıntısı)")
            await think(0.4)
            st, _ = await vu.r("POST", f"/requests/{row['request_id']}/payment", json={"bank_ref": f"YT-{random.randint(0, 10**6)}"}, group="POST /requests/{id}/payment")
            if st == 200:
                BIZ["odeme"] += 1
        await think(1.5)


async def ops_loop(vus: dict, deadline: float):
    """ADMIN, İK, yemekhane ve departman başkanı işleri dönüşümlü."""
    n = 0
    while time.time() < deadline:
        n += 1
        role = ("admin", "hr", "cafeteria", "head")[n % 4]
        vu = vus.get(role)
        if not vu:
            await think(1)
            continue
        if role == "admin":
            await vu.r("GET", random.choice(["/reports/department-spend", "/reports/approval-duration", "/reports/license-cost"]), params={"limit": 100})
            await vu.r("GET", "/employees", params={"q": random.choice(["a", "e", "ay", "mer", "kaya"]), "limit": 20})
            await vu.r("GET", "/manage/department")
        elif role == "hr":
            st, rows = await vu.r("GET", "/employees", params={"q": random.choice(["ahmet", "ay", "ya"]), "limit": 10})
            if rows:
                e = random.choice(rows)["employee_id"]
                await vu.r("GET", f"/employees/{e}")
                await vu.r("GET", f"/employees/{e}/leave-balances")
        elif role == "cafeteria":
            st, r = await vu.r("POST", "/manage/dish", json={"name": f"YT yemek {random.randint(0, 10**9)}", "category": "Ana", "calories": 400, "is_vegetarian": False})
            if st == 200:
                BIZ["yemek_olusturuldu"] += 1
            await vu.r("GET", "/menus", params={"start": date.today().isoformat()})
        else:
            await vu.r("GET", "/reports/department-spend", params={"limit": 100})
            await vu.r("GET", "/approvals", params={"limit": 25})
        await think(1.5)


# ---------------------------------------------------------------- kaynak izleme
class Monitor(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.samples, self.stop = [], False

    def run(self):
        while not self.stop:
            try:
                out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}", "workdesk-lt-api-1", "workdesk-lt-db-1"],
                                     capture_output=True, text=True, timeout=20).stdout
                act = c.sql("select count(*) from pg_stat_activity where state='active' and datname='workdesk'")[0][0]
                row = {"t": time.time(), "db_active": int(act)}
                for line in out.splitlines():
                    n, cpu, mem = line.split("|")
                    row[n.split("-")[-2]] = {"cpu": float(cpu.strip("%")), "mem": mem.split("/")[0].strip()}
                self.samples.append(row)
            except Exception:
                pass
            time.sleep(4)


# ---------------------------------------------------------------- hesap havuzu
def pools(n_max: int):
    """Çalışan havuzu: az sayıda yöneticinin doğrudan astları (onay yükü sınırlı sayıda onaylayıcıya düşer)."""
    rows = c.sql(f"""
      WITH mgr AS (
        SELECT e.manager_id, count(*) AS n FROM employee e JOIN user_account u USING(employee_id)
        JOIN employee m ON m.employee_id = e.manager_id AND m.is_active JOIN user_account mu ON mu.employee_id = m.employee_id
        WHERE e.is_active AND e.manager_id IS NOT NULL GROUP BY 1 HAVING count(*) >= 5 ORDER BY n DESC, 1 LIMIT 80)
      SELECT u.username, e.employee_id, mu.username AS mgr, dhu.username AS head
      FROM employee e JOIN user_account u USING(employee_id) JOIN mgr ON mgr.manager_id = e.manager_id
      JOIN user_account mu ON mu.employee_id = e.manager_id
      JOIN department d ON d.dept_id = e.dept_id LEFT JOIN user_account dhu ON dhu.employee_id = d.head_employee_id
      WHERE e.is_active AND u.username NOT IN ('mert.kaya','aylin.celik','kerem.aydin') ORDER BY mgr.n DESC, e.manager_id, e.employee_id LIMIT {n_max}""")
    return [{"user": r[0], "eid": int(r[1]), "mgr": r[2], "head": r[3] or None} for r in rows]


EXCLUDE: set[str] = set()   # --exclude-demo: ajanların kullandığı demo hesapları yük havuzundan çıkarılır


def role_accounts():
    out = {}
    for role in ("FINANCE", "ADMIN", "HR", "CAFETERIA"):
        out[role] = [r[0] for r in c.sql(f"select u.username from employee_role er join app_role a using(role_id) join user_account u on u.employee_id=er.employee_id join employee e on e.employee_id=er.employee_id where a.code='{role}' and e.is_active order by 1")]
    out["HEAD"] = [r[0] for r in c.sql("select u.username from department d join user_account u on u.employee_id=d.head_employee_id order by 1")]
    return {k: [u for u in v if u not in EXCLUDE] for k, v in out.items()}


async def login_all(cl: httpx.AsyncClient, names: list[str]) -> dict[str, VU]:
    sem = asyncio.Semaphore(24)
    out: dict[str, VU] = {}

    async def one(u):
        async with sem:
            for attempt in range(3):
                try:
                    r = await cl.post("/auth/token", data={"username": u, "password": PASSWORD})
                    if r.status_code == 200:
                        tok = r.json()["access_token"]
                        me = await cl.get("/me", headers={"Authorization": f"Bearer {tok}"})
                        out[u] = VU(cl, u, tok, me.json()["employee_id"])
                        return
                except Exception:
                    await asyncio.sleep(1)
    t = time.time()
    await asyncio.gather(*(one(u) for u in names))
    print(f"  {len(out)}/{len(names)} hesap girişi yapıldı ({time.time() - t:.1f} sn)")
    return out


# ---------------------------------------------------------------- basamak (çok süreçli üretici)
def summarize(rows, secs):
    by = collections.defaultdict(list)
    for t, g, st, ms in rows:
        by[g].append((st, ms))
    all_ms = [ms for _, _, st, ms in rows if st > 0]
    def p(vals, q):
        if not vals: return 0
        s = sorted(vals); return s[min(len(s) - 1, int(round(q / 100 * (len(s) - 1))))]
    groups = {}
    for g, v in by.items():
        ms = [m for st, m in v if st > 0]
        groups[g] = {"n": len(v), "p50": round(p(ms, 50), 1), "p95": round(p(ms, 95), 1), "p99": round(p(ms, 99), 1), "max": round(max(ms, default=0), 1),
                     "5xx": sum(1 for st, _ in v if st >= 500), "timeout": sum(1 for st, _ in v if st < 0),
                     "4xx": sum(1 for st, _ in v if 400 <= st < 500)}
    return {"requests": len(rows), "rps": round(len(rows) / secs, 1), "p50": round(p(all_ms, 50), 1), "p95": round(p(all_ms, 95), 1), "p99": round(p(all_ms, 99), 1),
            "max": round(max(all_ms, default=0), 1), "5xx": sum(1 for r in rows if r[2] >= 500), "timeout": sum(1 for r in rows if r[2] < 0),
            "groups": groups}


def split_stage(n: int, emp_pool, extras, k: int):
    """Bir basamağın SK dağılımı ve süreçlere paylaştırılması. Çalışanlar yöneticilerine göre gruplanır; her yönetici tek süreçtedir."""
    n_appr = max(1, round(n * 0.10)); n_fin = max(1, round(n * 0.02)) if n >= 20 else 0; n_ops = max(1, round(n * 0.03)) if n >= 20 else 0
    n_emp = max(2, n - n_appr - n_fin - n_ops)
    emp = emp_pool[:n_emp]
    mgrs = []
    for e in emp:
        if e["mgr"] not in mgrs:
            mgrs.append(e["mgr"])
    owner = {m: i % k for i, m in enumerate(mgrs)}
    plans = [{"emps": [], "approvers": [], "fin": 0, "ops": 0, "n_appr": 0} for _ in range(k)]
    for e in emp:
        plans[owner[e["mgr"]]]["emps"].append(e["user"])
    heads_by_owner = [set() for _ in range(k)]
    for e in emp:
        if e["head"]:
            heads_by_owner[owner[e["mgr"]]].add(e["head"])
    for i in range(k):
        plans[i]["approvers"] = sorted({m for m, o in owner.items() if o == i} | heads_by_owner[i])
    # rol hesapları (FINANCE/ADMIN adımları), finans ve yönetim işleri 0. süreçte
    plans[0]["approvers"] = sorted(set(plans[0]["approvers"]) | set(extras["FINANCE"]) | set(extras["ADMIN"]))
    plans[0]["fin"], plans[0]["ops"] = n_fin, n_ops
    total_ap = sum(1 for pl in plans if pl["approvers"])
    given = 0
    for i, pl in enumerate(plans):
        if pl["approvers"]:
            share = max(1, round(n_appr * len(pl["approvers"]) / sum(len(q["approvers"]) for q in plans)))
            pl["n_appr"] = min(share, len(pl["approvers"]))
    return {"n": n, "n_emp": n_emp, "n_appr": sum(pl["n_appr"] for pl in plans), "n_fin": n_fin, "n_ops": n_ops, "plans": plans}


async def child_stage(plan, accts, extras, secs, t_start):
    REC.clear(); BIZ.clear(); ERRS.clear()
    await asyncio.sleep(max(0, t_start - time.time()))
    deadline = time.time() + secs
    ramp = min(8.0, secs / 6)
    tasks = []

    async def staggered(coro_fn):
        await asyncio.sleep(random.uniform(0, ramp)); await coro_fn()
    for u in plan["emps"]:
        vu = accts[u]
        tasks.append(asyncio.create_task(staggered(lambda vu=vu: employee_loop(vu, deadline))))
    vus = [accts[u] for u in plan["approvers"] if u in accts]
    random.shuffle(vus)
    for i in range(plan["n_appr"]):
        g = vus[i::plan["n_appr"]]
        tasks.append(asyncio.create_task(staggered(lambda g=g: approver_loop(g, deadline))))
    for k in range(plan["fin"]):
        vu = accts[extras["FINANCE"][k % len(extras["FINANCE"])]]
        tasks.append(asyncio.create_task(staggered(lambda vu=vu: finance_loop(vu, deadline))))
    for k in range(plan["ops"]):
        ops = {"admin": accts[extras["ADMIN"][k % len(extras["ADMIN"])]], "hr": accts[extras["HR"][k % len(extras["HR"])]],
               "cafeteria": accts[extras["CAFETERIA"][k % len(extras["CAFETERIA"])]], "head": accts[extras["HEAD"][k % len(extras["HEAD"])]]}
        tasks.append(asyncio.create_task(staggered(lambda ops=ops: ops_loop(ops, deadline))))
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
    else:
        await asyncio.sleep(max(0, deadline - time.time()))
    return {"rec": list(REC), "biz": dict(BIZ), "errs": ERRS[:40], "n_errs": len(ERRS)}


async def child_async(idx, plans_per_stage, names, extras, secs, schedule, conn):
    limits = httpx.Limits(max_connections=800, max_keepalive_connections=400)
    async with httpx.AsyncClient(base_url=BASE, timeout=60, limits=limits) as cl:
        accts = await login_all(cl, sorted(names))
        await load_catalogs(accts[extras["ADMIN"][0]])
        conn.send(("ready", idx))
        for stage_i, t_start in enumerate(schedule):
            res = await child_stage(plans_per_stage[stage_i], accts, extras, secs, t_start)
            conn.send(("stage", stage_i, res))


def child_main(idx, plans_per_stage, names, extras, secs, schedule, conn):
    random.seed(372 + idx)
    try:
        asyncio.run(child_async(idx, plans_per_stage, names, extras, secs, schedule, conn))
    except Exception as exc:
        conn.send(("error", idx, repr(exc)))
        raise


def print_stage(s):
    print(f"\n--- {s['vu']} SK ({s['employees']} çalışan, {s['approver_vus']} onaylayıcı, {s['finance_vus']} finans, {s['ops_vus']} yönetim; {s['procs']} üretici süreci) · {s['secs']} sn ---")
    print(f"  istek {s['requests']} · {s['rps']} istek/sn · p50 {s['p50']} ms · p95 {s['p95']} ms · p99 {s['p99']} ms · en yavaş {s['max']} ms")
    print(f"  hata: 5xx {s['5xx']}, zaman aşımı {s['timeout']}, beklenmeyen 4xx/diğer {s['errors'] - s['5xx'] - s['timeout']} · kilitlenme (deadlock) {s['deadlocks']}")
    print(f"  iş: {s['business']}")
    top = sorted(s["groups"].items(), key=lambda kv: -kv[1]["p95"])[:6]
    print("  en yavaş uçlar (p95): " + "; ".join(f"{g} {v['p95']} ms (n={v['n']})" for g, v in top))
    if s["error_groups"]:
        print("  hata grupları:", s["error_groups"])


def run_all(stages, secs, tag, procs_per_vu=70):
    import multiprocessing as mp
    n_max = max(stages)
    k = max(1, min(8, -(-n_max // procs_per_vu)))
    emp_pool = [e for e in pools(int(n_max * 0.86) + 4 + (60 if EXCLUDE else 0)) if not ({e['user'], e['mgr'], e['head']} & EXCLUDE)]
    extras = role_accounts()
    print(f"çalışan havuzu {len(emp_pool)}, yönetici {len({e['mgr'] for e in emp_pool})}, finans {len(extras['FINANCE'])}, admin {len(extras['ADMIN'])}; {k} üretici süreci")
    splits = [split_stage(n, emp_pool, extras, k) for n in stages]
    ctx = mp.get_context("spawn")
    conns, procs = [], []
    gap = 6
    ready_deadline = None
    # her sürecin ihtiyaç duyduğu hesaplar
    names_for = []
    for i in range(k):
        names = set()
        for sp in splits:
            names |= set(sp["plans"][i]["emps"]) | set(sp["plans"][i]["approvers"])
        if i == 0:
            names |= set(extras["FINANCE"]) | set(extras["ADMIN"]) | set(extras["HR"]) | set(extras["CAFETERIA"]) | set(extras["HEAD"])
        names |= {extras["ADMIN"][0]}
        names_for.append(sorted(names))
    # zamanlama: tüm süreçler hazır olunca başlangıç belirlenir; önce hazır sinyali bekleriz, sonra programı gönderemeyiz, bu yüzden
    # programı ileri bir mutlak zamana göre kurarız (giriş süresi için pay bırakılır).
    t0 = time.time() + 25
    schedule = [t0 + i * (secs + gap) for i in range(len(stages))]
    for i in range(k):
        parent, child = ctx.Pipe()
        pr = ctx.Process(target=child_main, args=(i, [sp["plans"][i] for sp in splits], names_for[i], extras, secs, schedule, child))
        pr.start(); conns.append(parent); procs.append(pr)
    for cn in conns:
        msg = cn.recv()
        if msg[0] != "ready":
            print("HAZIRLIK HATASI:", msg); [p.terminate() for p in procs]; sys.exit(2)
    print(f"  tüm süreçler hazır; ilk basamak {max(0, schedule[0] - time.time()):.0f} sn sonra")
    mon = Monitor(); mon.start()
    out = []
    for si, sp in enumerate(splits):
        time.sleep(max(0, schedule[si] - time.time()))
        m0 = len(mon.samples)
        dead0 = c.sql("select deadlocks from pg_stat_database where datname='workdesk'")[0]
        w0 = time.time()
        recs, biz, errs, n_errs = [], collections.Counter(), [], 0
        for cn in conns:
            msg = cn.recv()
            if msg[0] == "error":
                print("SÜREÇ HATASI", msg); continue
            _, _, res = msg
            recs += res["rec"]; biz.update(res["biz"]); errs += res["errs"]; n_errs += res["n_errs"]
        wall = secs
        s = summarize(recs, wall)
        dead1 = c.sql("select deadlocks from pg_stat_database where datname='workdesk'")[0]
        s.update({"vu": sp["n"], "employees": sp["n_emp"], "approver_vus": sp["n_appr"], "finance_vus": sp["n_fin"], "ops_vus": sp["n_ops"], "procs": k, "secs": secs,
                  "business": dict(biz), "deadlocks": int(dead1[0]) - int(dead0[0]), "errors": n_errs, "error_samples": errs[:25],
                  "error_groups": dict(collections.Counter(f"{e['group']} -> {e['status']}" for e in errs).most_common(15))})
        ms = mon.samples[m0:]
        if ms:
            s["resources"] = {"api_cpu_max": max(x.get("api", {}).get("cpu", 0) for x in ms), "db_cpu_max": max(x.get("db", {}).get("cpu", 0) for x in ms),
                              "api_mem": ms[-1].get("api", {}).get("mem"), "db_mem": ms[-1].get("db", {}).get("mem"), "db_active_max": max(x["db_active"] for x in ms)}
        print_stage(s)
        if "resources" in s:
            print("  kaynak:", s["resources"])
        out.append(s)
    mon.stop = True
    for p in procs:
        p.join(timeout=30)
    c.dump(f"{RESULTS_DIR}/load{('_' + tag) if tag else ''}.json", {"base": BASE, "secs": secs, "stages": out})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stages", nargs="*", type=int, default=[10, 50, 100, 200, 400])
    ap.add_argument("--secs", type=int, default=60)
    ap.add_argument("--tag", default="")
    ap.add_argument("--per-proc", type=int, default=70, help="bir üretici sürecinin taşıyacağı en çok SK")
    ap.add_argument("--exclude-demo", action="store_true", help="AI ajanlarının kullandığı demo hesaplarını yük havuzundan çıkar")
    a = ap.parse_args()
    if a.exclude_demo:
        EXCLUDE.update(c.DEMO.values())
    out = run_all(a.stages, a.secs, a.tag, a.per_proc)
    bad = [s for s in out if s["5xx"] or s["timeout"]]
    print("\n== YÜK ÖZETİ ==")
    print(f"{'SK':>5} {'istek/sn':>9} {'p50':>7} {'p95':>8} {'p99':>8} {'5xx':>5} {'timeout':>8} {'deadlock':>9}")
    for s in out:
        print(f"{s['vu']:>5} {s['rps']:>9} {s['p50']:>7} {s['p95']:>8} {s['p99']:>8} {s['5xx']:>5} {s['timeout']:>8} {s['deadlocks']:>9}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
