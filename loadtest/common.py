"""Ortak yardımcılar: API istemcisi (eşzamanlı ve eşzamansız), fiş üretimi, DB sorgusu, hesap havuzları.

Yalnızca httpx ve Pillow kullanır (backend/.venv'de kurulu). Hedef: izole yük testi yığını (loadtest/stack.py).
"""
import io
import json
import os
import random
import subprocess
import time
from datetime import date, datetime, timedelta

import httpx
from PIL import Image

BASE = os.environ.get("WD_URL", "http://127.0.0.1:18000")
PASSWORD = os.environ.get("WD_PASSWORD", "workdesk-demo-2026")  # data-gen demo parolası (yalnızca yerel)
DB_CONTAINER = os.environ.get("WD_DB_CONTAINER", "workdesk-lt-db-1")
EXAMPLES = os.path.join(os.path.dirname(__file__), "..", "backend", "examples")

# data-gen demo hesapları (data-gen/README.md)
DEMO = {
    "employee": "mert.kaya", "employee2": "aylin.celik", "employee3": "deniz.arslan",
    "lead": "kerem.aydin", "head": "ayse.demir",
    "finance": "selin.ozturk", "finance2": "burak.yildiz",
    "admin": "can.ozkan", "admin2": "elif.sahin",
    "hr": "zeynep.koc", "cafeteria": "hakan.polat",
}


def sql(query: str) -> list[list[str]]:
    """Veritabanı sahibi olarak salt okunur sorgu (doğrulama için). Satırlar '|' ile ayrılır."""
    out = subprocess.run(
        ["docker", "exec", "-i", DB_CONTAINER, "psql", "-U", "postgres", "-d", "workdesk", "-X", "-At", "-F", "|", "-c", query],
        capture_output=True, text=True, check=True).stdout
    return [line.split("|") for line in out.splitlines() if line]


def sql_exec(query: str) -> None:
    subprocess.run(["docker", "exec", "-i", DB_CONTAINER, "psql", "-U", "postgres", "-d", "workdesk", "-X", "-q",
                    "-v", "ON_ERROR_STOP=1", "-c", query], capture_output=True, text=True, check=True)


# ---------------------------------------------------------------- fişler
def receipt(kind: str = "jpg") -> tuple[str, bytes, str]:
    """Her çağrıda benzersiz (SHA-256 farklı) geçerli bir fiş: (dosya adı, bayt, mime)."""
    img = Image.frombytes("RGB", (48, 48), os.urandom(48 * 48 * 3))
    buf = io.BytesIO()
    if kind == "png":
        img.save(buf, "PNG")
        return "fis.png", buf.getvalue(), "image/png"
    if kind == "pdf":
        img.save(buf, "PDF")
        return "fis.pdf", buf.getvalue(), "application/pdf"
    img.save(buf, "JPEG", quality=70)
    return "fis.jpg", buf.getvalue(), "image/jpeg"


# ---------------------------------------------------------------- tarihler
def future_window(days: int = 1, spread: int = 400, base: date = date(2027, 2, 1)) -> tuple[str, str]:
    """Çakışma riskini azaltmak için rastgele bir tarih aralığı. Pencere her zaman `base` yılının içinde kalır
    (data-gen yalnızca bu yıl ve gelecek yıl için izin bakiyesi üretir)."""
    last = date(base.year, 12, 31) - timedelta(days=days)
    room = (last - base).days
    start = base + timedelta(days=random.randint(0, max(0, min(spread, room))))
    return start.isoformat(), (start + timedelta(days=days - 1)).isoformat()


def vehicle_window(hours: int = 3, days_ahead: int | None = None) -> tuple[str, str]:
    start = datetime.now().astimezone().replace(minute=0, second=0, microsecond=0) + timedelta(
        days=days_ahead if days_ahead is not None else random.randint(10, 700), hours=random.randint(0, 20))
    return start.isoformat(), (start + timedelta(hours=hours)).isoformat()


# ---------------------------------------------------------------- eşzamanlı istemci
class Api:
    """Bir kullanıcı oturumu. Hata fırlatmaz; (durum kodu, gövde) döndürür, çağıran doğrular."""

    def __init__(self, username: str | None = None, password: str = PASSWORD, base: str = BASE, timeout: float = 60.0):
        self.base, self.username = base, username
        self.http = httpx.Client(base_url=base, timeout=timeout)
        self.token = None
        self.me = None
        if username:
            self.login(username, password)

    def login(self, username, password=PASSWORD):
        r = self.http.post("/auth/token", data={"username": username, "password": password})
        if r.status_code != 200:
            raise RuntimeError(f"giriş başarısız {username}: {r.status_code} {r.text[:120]}")
        self.token = r.json()["access_token"]
        self.http.headers["Authorization"] = f"Bearer {self.token}"
        self.me = self.get("/me")[1]
        return self

    def call(self, method, path, **kw):
        t = time.perf_counter()
        r = self.http.request(method, path, **kw)
        self.last_ms = (time.perf_counter() - t) * 1000
        try:
            body = r.json()
        except Exception:
            body = r.content
        return r.status_code, body

    def get(self, path, **params): return self.call("GET", path, params=params or None)
    def post(self, path, json_=None, **kw): return self.call("POST", path, json=json_, **kw)
    def put(self, path, json_=None, **kw): return self.call("PUT", path, json=json_, **kw)
    def delete(self, path): return self.call("DELETE", path)

    def upload(self, path, name, data, mime, method="PUT", fields=None):
        return self.call(method, path, files={"file": (name, data, mime)}, data=fields or None)

    @property
    def eid(self): return self.me["employee_id"]


# ---------------------------------------------------------------- talep gövdeleri
def leave_body(type_id=1, days=1, title="İzin talebi", project_id=None, window=None):
    s, e = window or future_window(days)
    return {"request_type": "LEAVE", "title": title, "project_id": project_id,
            "leave": {"leave_type_id": type_id, "start_date": s, "end_date": e, "day_count": days}}


def expense_body(title="Masraf talebi", project_id=None):
    return {"request_type": "EXPENSE", "title": title, "project_id": project_id,
            "expense": {"business_purpose": "Müşteri ziyareti", "trip_start": None, "trip_end": None}}


def vehicle_body(title="Araç talebi", project_id=None, hours=3, days_ahead=None):
    s, e = vehicle_window(hours, days_ahead)
    return {"request_type": "VEHICLE", "title": title, "project_id": project_id,
            "vehicle": {"start_at": s, "end_at": e, "destination": "Ankara OSB", "purpose": "Müşteri demosu"}}


def software_body(product_id, seats=1, months=12, title="Yazılım talebi", project_id=None):
    return {"request_type": "SOFTWARE", "title": title, "project_id": project_id,
            "software": {"product_id": product_id, "seat_count": seats, "duration_months": months, "justification": "Yük testi"}}


def expense_item(category_id, amount="100.00", currency="TRY", spent_on=None, merchant="Test Market"):
    return {"category_id": category_id, "spent_on": spent_on or (date.today() - timedelta(days=3)).isoformat(),
            "merchant": merchant, "amount": amount, "currency_code": currency, "description": "yük testi"}


def pct(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))]


def dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, default=str)
