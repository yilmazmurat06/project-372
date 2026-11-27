"""Katman 3 + 4: talepler, alt türler, masraf kalemleri, fişler, vekâletler, onay adımları ve yan etkileri
(izin bakiyesi, araç ataması, lisans, ödeme).

Dağılımlar db/perf/DISTRIBUTIONS.md'dir. Talepler zaman sırasıyla simüle edilir; yan etkiler son onay
anının sırasıyla uygulanır. Böylece:
  - izin bakiyesi gerçek onaylı izinlerin toplamıdır; −5 sınırını aşacak son onay, functions.sql'deki
    gibi reddedilir (Emre'nin üreticisi bunu sonradan kırpıyordu),
  - araçlar çakışmasız atanır (EXCLUDE kısıtı),
  - vekâlet dönemlerindeki kişisel adımlara vekil karar verir.
"""

import bisect
import hashlib
import random
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from . import catalog
from .config import Settings
from .db import Loader
from .org import Org

TR = timezone(timedelta(hours=3))  # Türkiye 2016'dan beri sabit UTC+3 (Windows'ta tzdata gerekmesin)
N_REQUESTS = 300_000
TYPES, TYPE_WEIGHTS = ["LEAVE", "EXPENSE", "VEHICLE", "SOFTWARE"], [18, 46, 12, 24]
ROLE_ID = {"HR": 4, "FINANCE": 5, "ADMIN": 7}
DOW_FACTOR = {1: 1.8, 2: 1.2, 3: 1.0, 4: 1.0, 5: 0.8, 6: 0.08, 7: 0.08}
DEPT_EXPENSE_FACTOR = {6: 1.7, 20: 1.6, 8: 1.3, 9: 1.2, 7: 1.2, 2: 0.7, 18: 0.7, 4: 0.8, 3: 0.9}

CATEGORY_WEIGHTS = [35, 25, 12, 4, 8, 6, 6, 4]           # expense_category 1..8
CATEGORY_MEDIAN_TRY = [450, 600, 1800, 3500, 1500, 1800, 1200, 800]
CURRENCY_WEIGHTS = {"TRY": 15, "EUR": 2, "USD": 2, "GBP": 1}  # ≈ %25 döviz
FX_APPROX = {"TRY": 1, "EUR": 38, "USD": 35, "GBP": 45}  # tutarı dövize çevirmek için kaba kur
MERCHANTS_TR = {
    1: ["Kahve Dünyası", "Simit Sarayı", "Köfteci Yusuf", "Big Chefs", "Midpoint", "Nusr-Et", "Starbucks", "Kebapçı İskender"],
    2: ["BiTaksi", "Uber", "Pegasus", "AJet", "Türk Hava Yolları", "Metro Turizm", "Shell", "Opet"],
    3: ["Hilton Garden Inn", "Divan", "Radisson Blu", "Ramada", "Wyndham", "Point Hotel"],
    4: ["Udemy", "BilgeAdam", "Coursera", "Patika.dev", "Linux Foundation"],
    5: ["JetBrains", "GitHub", "Figma", "Notion", "Miro"],
    6: ["Günaydın Steakhouse", "Hünkar Lokantası", "Mikla", "Develi"],
    7: ["Migros", "D&R", "Teknosa", "MediaMarkt", "Bauhaus"],
    8: ["PTT", "Yurtiçi Kargo", "Aras Kargo", "Kırtasiye Dünyası"],
}
MERCHANTS_FX = {
    1: ["Café Einstein", "Pret A Manger", "Starbucks", "Dishoom", "Vapiano"],
    2: ["Uber", "Deutsche Bahn", "Lufthansa", "Heathrow Express", "Lyft"],
    3: ["Hilton", "Marriott", "Holiday Inn", "NH Hotels", "Premier Inn"],
    4: ["Coursera", "O'Reilly", "AWS Training", "Pluralsight"],
    5: ["Atlassian", "Slack", "Zoom", "Datadog"],
    6: ["The Ivy", "Nobu", "Borchardt"],
    7: ["Amazon", "Apple Store", "Staples"],
    8: ["DHL", "FedEx", "UPS"],
}
EXPENSE_PURPOSES = ["Müşteri ziyareti", "Eğitim", "Konferans", "Saha kurulumu", "Ekip toplantısı", "Satış görüşmesi", "Ofis alımı"]
DESTINATIONS = ["Ankara OSB", "Gebze", "İstanbul Levent", "Bursa", "İzmir", "Eskişehir", "Konya", "Kocaeli", "Kayseri", "Teknokent"]
VEHICLE_PURPOSES = ["Müşteri ziyareti", "Saha kurulumu", "Teslimat", "Fuar", "Eğitim"]
SOFTWARE_REASONS = ["Proje ihtiyacı", "Yeni ekip üyesi", "Lisans yenileme", "Performans ve verimlilik", "Müşteri gereksinimi"]
REJECT_REASONS = {
    "LEAVE": ["Proje teslim haftası", "Ekipte aynı tarihlerde izin var", "Tarihler uygun değil"],
    "EXPENSE": ["Fiş okunaksız", "Kategori limiti aşıldı", "İş amacı belirtilmemiş"],
    "VEHICLE": ["Toplu taşıma yeterli", "Tarihler uygun değil"],
    "SOFTWARE": ["Mevcut lisans yeterli", "Bütçe onaylanmadı", "Alternatif araç kullanılıyor"],
}
LEAVE_TYPE_WEIGHTS = [9, 2, 1]                      # yıllık, mazeret, ücretsiz
LEAVE_DAYS, LEAVE_DAY_WEIGHTS = [1, 2, 3, 5, 7, 10, 14], [42, 22, 13, 11, 8, 3, 1]


@dataclass(slots=True)
class Step:
    step_no: int
    kind: str
    approver_id: int | None
    role_id: int | None
    duration: timedelta
    status: str = "WAITING"
    decided_by: int | None = None
    delegation_id: int | None = None
    activated_at: datetime | None = None
    decided_at: datetime | None = None
    comment: str | None = None


@dataclass(slots=True)
class Request:
    request_id: int
    requester_id: int
    rtype: str
    created_at: datetime
    project_id: int | None = None
    outcome: str = ""
    status: str = "DRAFT"
    title: str = ""
    description: str | None = None
    priority: str = "NORMAL"
    updated_at: datetime | None = None
    closed_at: datetime | None = None
    amount_try: Decimal = Decimal(0)        # masraf: kalemlerin TL toplamı; yazılım: aylık katalog maliyeti
    sub: dict = field(default_factory=dict)  # alt tür alanları
    items: list = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)


class Simulator:
    def __init__(self, settings: Settings, rng: random.Random, org: Org, rates):
        self.s, self.rng, self.org, self.rates = settings, rng, org, rates
        self.now = datetime.now(TR).replace(microsecond=0)
        self.role_members = {
            code: sorted(org.roles[code]) for code in ("HR", "FINANCE", "ADMIN")
        }
        self.parent = {d: p for d, (_, p) in catalog.DEPARTMENTS.items()}
        self.role_code = {v: k for k, v in ROLE_ID.items()}
        self.member_of: dict[int, list[tuple[int, date, date | None]]] = {}
        for pid, eid, joined, left, _ in org.memberships:
            self.member_of.setdefault(eid, []).append((pid, joined, left))
        self.products = catalog.SOFTWARE
        self.leave_names = [n for n, *_ in catalog.LEAVE_TYPES]
        self.delegations: list[tuple] = []
        self.delegations_by: dict[int, list[tuple]] = {}
        self.requests: list[Request] = []
        self.balances: dict[tuple[int, int, int], list[int]] = {}  # (çalışan, tür, yıl) -> [hak, kullanılan]
        self.licenses: list[tuple] = []
        self.payments: list[tuple] = []

    # ---------------------------------------------------------------- yardımcılar
    def rate(self, code: str, day: date) -> Decimal:
        if code == "TRY":
            return Decimal(1)
        series = self.rates[code]
        i = bisect.bisect_right(series, (day, Decimal("Infinity"))) - 1
        return series[i][1]

    def choose_requester_days(self) -> list[datetime]:
        """Pazartesi 1,8× ... hafta sonu 0,08×; şirket büyüdükçe talep 0,8× -> 1,2×."""
        days, weights = [], []
        span = (self.s.end - self.s.start).days
        day = self.s.start
        while day < self.s.end:
            days.append(day)
            weights.append(DOW_FACTOR[day.isoweekday()] * (0.8 + 0.4 * (day - self.s.start).days / span))
            day += timedelta(days=1)
        picked = sorted(self.rng.choices(days, weights, k=N_REQUESTS))
        stamps = []
        for d in picked:
            t = datetime.combine(d, time(8), TR) + timedelta(seconds=self.rng.randint(0, 10 * 3600))
            stamps.append(min(t, self.now - timedelta(hours=2)))
        return sorted(stamps)

    # ---------------------------------------------------------------- vekâlet
    def build_delegations(self) -> None:
        """Onaylayıcılar (başkanlar ve takım liderleri) yılda ~3 kez izne çıkıp vekâlet bırakır."""
        emp = self.org.employees
        leads_by_dept: dict[int, list[int]] = {}
        for e in emp.values():
            if 21 <= e.employee_id <= 120:
                leads_by_dept.setdefault(e.dept_id, []).append(e.employee_id)
        did = 0
        for person in range(1, 121):
            e = emp[person]
            candidates = [x for x in leads_by_dept.get(e.dept_id, []) if x != person]
            if e.manager_id:
                candidates.append(e.manager_id)
            if not candidates:
                continue
            day = max(self.s.start, e.hire_date) + timedelta(days=self.rng.randint(10, 120))
            while day < self.s.end:
                length = self.rng.choice([3, 4, 5, 5, 7, 10])
                did += 1
                kind = None if self.rng.random() < 0.7 else self.rng.choice(TYPES)
                row = (did, person, self.rng.choice(candidates), day, day + timedelta(days=length - 1), kind,
                       self.rng.choice(["Yıllık izin", "Yurt dışı konferans", "Eğitim", "Sağlık izni"]))
                self.delegations.append(row)
                self.delegations_by.setdefault(person, []).append(row)
                day += timedelta(days=length + self.rng.randint(30, 100))  # çakışma yok (EXCLUDE)

    def delegate_for(self, approver: int, when: datetime, rtype: str, requester: int):
        for did, _, delegate, start, end, kind, _ in self.delegations_by.get(approver, ()):
            if start <= when.date() <= end and kind in (None, rtype) and delegate != requester:
                return did, delegate
        return None

    # ---------------------------------------------------------------- onay zinciri
    def resolve(self, req: Request, kind: str, previous: list[int]) -> tuple[int | None, int | None]:
        """(kişi, rol) döndürür; tam biri doludur. Uygun kişi yoksa ADMIN rolüne düşer (YETKILENDIRME_MODELI §5)."""
        emp = self.org.employees[req.requester_id]
        if kind in ROLE_ID:
            return None, ROLE_ID[kind]
        if kind == "PROJECT_LEAD":
            person = self.org.projects[req.project_id].lead_employee_id if req.project_id else emp.manager_id
            if person is None or person == req.requester_id:
                person = emp.manager_id
        else:  # DEPT_HEAD: departman zincirinde yukarı, talep sahibi ve önceki onaylayıcılar dışındaki ilk başkan
            dept, person = emp.dept_id, None
            while dept is not None:
                if dept != req.requester_id and dept not in previous:
                    person = dept  # başkan kimliği = departman kimliği
                    break
                dept = self.parent[dept]
        if person is None or person == req.requester_id:
            return None, ROLE_ID["ADMIN"]
        return person, None

    def step_duration(self, kind: str, person: int | None, project_id: int | None) -> timedelta:
        mean = 1.2 if person is None else 3.2 if person % 7 == 0 else 0.6   # yavaş onaylayıcılar (Q2)
        if project_id is not None and project_id % 10 == 0:                  # yavaş projeler (Q7)
            mean *= 1.8
        return timedelta(days=self.rng.expovariate(1 / mean))

    def role_decider(self, role_id: int, requester: int) -> int:
        members = self.role_members[self.role_code[role_id]]
        while True:
            m = self.rng.choice(members)
            if m != requester:
                return m

    # ---------------------------------------------------------------- alt türler
    def make_subtype(self, req: Request) -> None:
        rng, created = self.rng, req.created_at
        if req.rtype == "LEAVE":
            lt = rng.choices([1, 2, 3], LEAVE_TYPE_WEIGHTS)[0]
            days = rng.choices(LEAVE_DAYS, LEAVE_DAY_WEIGHTS)[0]
            if lt == 2:
                days = min(days, 3)
            start = created.date() + timedelta(days=rng.randint(3, 42))
            req.sub = {"leave_type_id": lt, "start_date": start, "end_date": start + timedelta(days=days - 1),
                       "day_count": days, "balance_applied": False}
            req.title = f"{self.leave_names[lt - 1]}: {days} gün"
        elif req.rtype == "EXPENSE":
            emp = self.org.employees[req.requester_id]
            factor = DEPT_EXPENSE_FACTOR.get(emp.dept_id, 1.0)
            n_items = 1 + bisect.bisect_right([0.45, 0.75, 0.90, 0.97], rng.random())
            total = Decimal(0)
            for item_no in range(1, n_items + 1):
                cat = rng.choices(range(1, 9), CATEGORY_WEIGHTS)[0]
                ccy = rng.choices(list(CURRENCY_WEIGHTS), list(CURRENCY_WEIGHTS.values()))[0]
                spent = max(created.date() - timedelta(days=rng.randint(1, 10)), self.s.rates_start + timedelta(days=3))
                noise = 2.718281828 ** ((rng.random() + rng.random() + rng.random() - 1.5) * 1.7)
                amount = Decimal(CATEGORY_MEDIAN_TRY[cat - 1] * noise * factor / FX_APPROX[ccy]).quantize(Decimal("0.01"))
                amount = max(amount, Decimal("1.00"))
                merchants = MERCHANTS_TR if ccy == "TRY" else MERCHANTS_FX
                req.items.append((item_no, cat, spent, rng.choice(merchants[cat]), amount, ccy))
                total += amount * self.rate(ccy, spent)
            req.amount_try = total.quantize(Decimal("0.01"), ROUND_HALF_UP)  # = v_expense_request_total.total_try
            spent_days = [i[2] for i in req.items]
            purpose = rng.choice(EXPENSE_PURPOSES)
            req.sub = {"business_purpose": purpose, "trip_start": min(spent_days), "trip_end": max(spent_days)}
            req.title = f"{purpose} masrafları"
        elif req.rtype == "VEHICLE":
            start = datetime.combine(created.date() + timedelta(days=rng.randint(2, 13)), time(8), TR) \
                + timedelta(minutes=30 * rng.randint(0, 4))
            dest, purpose = rng.choice(DESTINATIONS), rng.choice(VEHICLE_PURPOSES)
            req.sub = {"start_at": start, "end_at": start + timedelta(hours=rng.randint(3, 8)),
                       "destination": dest, "purpose": purpose, "vehicle_id": None, "is_active": True}
            req.title = f"{dest}: {purpose.lower()}"
        else:
            pid = rng.randint(1, len(self.products))
            seats = rng.choices([1, 2, 3, 5], [7, 1, 1, 1])[0]
            months = rng.choice([12, 12, 12, 6, 24, 3])
            vendor, name, cost = self.products[pid - 1]
            req.amount_try = Decimal(cost * seats)
            req.sub = {"product_id": pid, "seat_count": seats, "duration_months": months,
                       "justification": rng.choice(SOFTWARE_REASONS)}
            req.title = f"{vendor} {name} lisansı ({seats} kişi)"

    # ---------------------------------------------------------------- talep
    def outcome(self, created: datetime) -> str:
        age = self.now - created
        r = self.rng.random()
        if age < timedelta(days=10):
            return "PENDING" if r < 0.55 else "OK" if r < 0.85 else "DRAFT" if r < 0.90 else "REJECTED" if r < 0.96 else "CANCELLED"
        if age < timedelta(days=30):
            return "OK" if r < 0.70 else "REJECTED" if r < 0.78 else "CANCELLED" if r < 0.83 else "DRAFT" if r < 0.88 else "PENDING"
        return "OK" if r < 0.80 else "REJECTED" if r < 0.88 else "CANCELLED" if r < 0.93 else "DRAFT" if r < 0.995 else "PENDING"

    def build_request(self, rid: int, created: datetime, hires: list, by_hire: list) -> Request:
        rng = self.rng
        k = bisect.bisect_left(hires, created.date())  # yalnızca o gün işe girmiş olanlar talep açar
        req = Request(rid, by_hire[rng.randrange(max(k, 1))], rng.choices(TYPES, TYPE_WEIGHTS)[0], created)
        if rng.random() < 0.75:
            day = created.date()  # yalnızca o gün üyesi olduğu (kapanmamış) projeler
            own = [p for p, joined, left in self.member_of.get(req.requester_id, ()) if joined <= day and (left is None or day < left)]
            req.project_id = rng.choice(own) if own else None
        req.priority = rng.choice(["LOW", "NORMAL", "NORMAL", "NORMAL", "NORMAL", "NORMAL", "HIGH"])
        self.make_subtype(req)
        req.outcome = self.outcome(created)
        if req.outcome == "REJECTED" and req.rtype in ("LEAVE", "VEHICLE") and req.project_id and req.project_id % 5 == 0:
            req.outcome = "OK"  # hiç reddedilmeyen projeler (Q7)
        if req.outcome != "DRAFT":
            self.build_steps(req)
        self.finish(req)
        return req

    def build_steps(self, req: Request) -> None:
        previous: list[int] = []
        for rtype, step_no, kind, min_amount in catalog.APPROVAL_RULES:
            if rtype != req.rtype or (min_amount is not None and req.amount_try <= min_amount):
                continue
            person, role = self.resolve(req, kind, previous)
            if person:
                previous.append(person)
            req.steps.append(Step(len(req.steps) + 1, kind, person, role, self.step_duration(kind, person, req.project_id)))
        t = req.created_at + timedelta(minutes=5)
        for st in req.steps:  # her adım bir öncekinin kararıyla açılır
            st.activated_at, st.decided_at = t, t + st.duration
            t = st.decided_at

    def decide(self, req: Request, st: Step, status: str, comment: str | None = None) -> None:
        st.status, st.comment = status, comment
        if st.role_id:
            st.decided_by = self.role_decider(st.role_id, req.requester_id)
        else:
            delegation = self.delegate_for(st.approver_id, st.decided_at, req.rtype, req.requester_id)
            if delegation and self.rng.random() < 0.85:
                st.delegation_id, st.decided_by = delegation
            else:
                st.decided_by = st.approver_id

    def finish(self, req: Request) -> None:
        """Sonuca göre adım durumlarını ve talep durumunu belirler. Geleceğe düşen karar beklemede kalır."""
        steps, now = req.steps, self.now - timedelta(minutes=1)
        if req.outcome == "DRAFT":
            req.status, req.updated_at = "DRAFT", req.created_at
            return
        n = len(steps)
        cur = n if req.outcome == "OK" else self.rng.randint(1, n)
        last = cur if req.outcome in ("OK", "REJECTED") else cur - 1  # kararı verilmiş son adım
        if last and steps[last - 1].decided_at > now:  # karar henüz verilmemiş olmalı: beklemede kalır
            req.outcome = "PENDING"
            cur = next(i for i, st in enumerate(steps, 1) if st.decided_at > now)
        for i, st in enumerate(steps, 1):
            if i < cur or (i == cur and req.outcome == "OK"):
                self.decide(req, st, "APPROVED", "Uygun" if self.rng.random() < 0.3 else None)
            elif i == cur and req.outcome == "REJECTED":
                self.decide(req, st, "REJECTED", self.rng.choice(REJECT_REASONS[req.rtype]))
            elif i == cur and req.outcome == "PENDING":
                st.status, st.decided_at = "PENDING", None
            elif i == cur:  # CANCELLED: açık adım atlanır, iptal anı açılıştan sonra
                st.status = "SKIPPED"
                st.decided_at = min(st.activated_at + st.duration * self.rng.random(), now)
            else:
                st.status = "WAITING" if req.outcome == "PENDING" else "SKIPPED"
                st.activated_at = st.decided_at = None
        if req.outcome == "PENDING":
            req.status, req.updated_at = "PENDING", steps[cur - 1].activated_at
            return
        end = steps[cur - 1].decided_at
        if req.outcome == "CANCELLED":
            steps[cur - 1].decided_at = None  # SKIPPED adımda karar zamanı tutulmaz
        req.status = {"OK": "APPROVED", "REJECTED": "REJECTED", "CANCELLED": "CANCELLED"}[req.outcome]
        req.updated_at = req.closed_at = end

    # ---------------------------------------------------------------- yan etkiler (son onay sırasıyla)
    def apply_effects(self) -> None:
        approved = sorted((r for r in self.requests if r.status == "APPROVED"), key=lambda r: r.closed_at)
        busy: dict[tuple[int, date], list[tuple[datetime, datetime]]] = {}
        vehicles = [v for v in range(1, 31) if not (v % 15 == 0 or v == 29)]  # bakımdaki/emekli araçlar atanmaz
        for req in approved:
            final = req.steps[-1]
            if req.rtype == "LEAVE":
                self.apply_leave(req, final)
            elif req.rtype == "VEHICLE":
                self.assign_vehicle(req, final, vehicles, busy)
            elif req.rtype == "SOFTWARE":
                req.status = "FULFILLED"
                day = final.decided_at.date()
                vendor, name, cost = self.products[req.sub["product_id"] - 1]
                unit = (Decimal(cost) * (1 + Decimal("0.12") * (day - self.s.start).days / 1460)).quantize(Decimal("0.01"))
                end = _add_months(day, req.sub["duration_months"]) - timedelta(days=1)
                for _ in range(req.sub["seat_count"]):
                    self.licenses.append((req.sub["product_id"], req.requester_id, req.request_id, day, end, unit))
            elif req.rtype == "EXPENSE":
                paid_at = final.decided_at + timedelta(hours=self.rng.uniform(4, 240))
                if paid_at < self.now - timedelta(hours=1) and self.rng.random() < 0.97:
                    payer = self.role_decider(ROLE_ID["FINANCE"], req.requester_id)
                    self.payments.append((req.request_id, req.amount_try, paid_at, payer, f"TR-EFT-{req.request_id:07d}"))
                    req.status, req.updated_at, req.closed_at = "FULFILLED", paid_at, paid_at

    def apply_leave(self, req: Request, final: Step) -> None:
        emp = self.org.employees[req.requester_id]
        year, lt = req.sub["start_date"].year, req.sub["leave_type_id"]
        bal = self.balances.setdefault((emp.employee_id, lt, year), [entitlement(lt, year, emp.hire_date), 0])
        if bal[0] - (bal[1] + req.sub["day_count"]) < -5:
            # functions.sql son onayı reddeder (−5 sınırı); onaylayıcı talebi bu gerekçeyle reddeder
            final.status, final.comment, req.status = "REJECTED", "Yetersiz izin bakiyesi", "REJECTED"
            return
        bal[1] += req.sub["day_count"]
        req.sub["balance_applied"] = True

    def assign_vehicle(self, req: Request, final: Step, vehicles: list[int], busy) -> None:
        sub = req.sub
        length = sub["end_at"] - sub["start_at"]
        start = sub["start_at"]
        if start < final.decided_at + timedelta(hours=12):  # gezi onaydan sonra olmalı
            start = datetime.combine(final.decided_at.date() + timedelta(days=1), start.timetz())
        for _ in range(30):
            free = [v for v in vehicles
                    if all(start >= e or start + length <= s for s, e in busy.get((v, start.date()), ()))]
            if free:
                v = self.rng.choice(free)
                busy.setdefault((v, start.date()), []).append((start, start + length))
                sub.update(vehicle_id=v, start_at=start, end_at=start + length)
                return
            start += timedelta(days=1)
        raise RuntimeError(f"talep {req.request_id} için boş araç bulunamadı")

    # ---------------------------------------------------------------- çalıştır
    def run(self) -> None:
        self.build_delegations()
        by_hire = sorted(self.org.employees, key=lambda e: self.org.employees[e].hire_date)
        hires = [self.org.employees[e].hire_date for e in by_hire]
        for rid, created in enumerate(self.choose_requester_days(), 1):
            self.requests.append(self.build_request(rid, created, hires, by_hire))
        self.apply_effects()
        for req in self.requests:  # vazgeçilen araç talebi aracı tutmaz
            if req.rtype == "VEHICLE":
                req.sub["is_active"] = req.status not in ("REJECTED", "CANCELLED")
        # Bakiye satırları: her çalışan, her izin türü, işe girdiği yıldan (en erken 2022) son izin yılına kadar
        last_year = max(r.sub["start_date"].year for r in self.requests if r.rtype == "LEAVE")
        for e in self.org.employees.values():
            for lt in (1, 2, 3):
                for year in range(max(2022, e.hire_date.year), last_year + 1):
                    self.balances.setdefault((e.employee_id, lt, year), [entitlement(lt, year, e.hire_date), 0])


def entitlement(leave_type: int, year: int, hired: date) -> int:
    if leave_type == 1:  # kıdemle 14 -> 26 gün (5 yılda bir +3)
        return min(26, 14 + (max(year - hired.year, 0) // 5) * 3)
    return 3 if leave_type == 2 else 0


def _add_months(day: date, months: int) -> date:
    m = day.month - 1 + months
    y, m = day.year + m // 12, m % 12 + 1
    for d in (day.day, 30, 29, 28):
        try:
            return date(y, m, d)
        except ValueError:
            continue
    raise ValueError(day)


def load(loader: Loader, settings: Settings, rng: random.Random, org: Org, rates) -> Simulator:
    print("== Katman 3-4: talepler, onaylar ve yan etkiler (simülasyon)")
    sim = Simulator(settings, rng, org, rates)
    sim.run()
    reqs = sim.requests

    loader.copy("approval_delegation", ["delegation_id", "delegator_id", "delegate_id", "start_date", "end_date",
                                        "request_type", "reason"], sim.delegations)
    loader.copy("request", ["request_id", "requester_id", "project_id", "request_type", "title", "description",
                            "priority", "status", "created_at", "updated_at", "closed_at"],
                ((r.request_id, r.requester_id, r.project_id, r.rtype, r.title, r.description, r.priority,
                  r.status, r.created_at, r.updated_at, r.closed_at) for r in reqs))
    loader.copy("leave_request", ["request_id", "leave_type_id", "start_date", "end_date", "day_count", "balance_applied"],
                ((r.request_id, *r.sub.values()) for r in reqs if r.rtype == "LEAVE"))
    loader.copy("expense_request", ["request_id", "business_purpose", "trip_start", "trip_end"],
                ((r.request_id, *r.sub.values()) for r in reqs if r.rtype == "EXPENSE"))
    loader.copy("vehicle_request", ["request_id", "start_at", "end_at", "destination", "purpose", "vehicle_id", "is_active"],
                ((r.request_id, *r.sub.values()) for r in reqs if r.rtype == "VEHICLE"))
    loader.copy("software_request", ["request_id", "product_id", "seat_count", "duration_months", "justification"],
                ((r.request_id, *r.sub.values()) for r in reqs if r.rtype == "SOFTWARE"))
    loader.copy("expense_item", ["request_id", "item_no", "category_id", "spent_on", "merchant", "amount", "currency_code"],
                ((r.request_id, *item) for r in reqs if r.rtype == "EXPENSE" for item in r.items))
    loader.copy("receipt_file", ["request_id", "item_no", "storage_path", "mime_type", "size_bytes", "sha256", "uploaded_at", "is_active"],
                receipts(reqs, rng))
    loader.copy("approval_step", ["request_id", "step_no", "approver_id", "approver_role_id", "decided_by_id",
                                  "delegation_id", "status", "activated_at", "decided_at", "comment"],
                ((r.request_id, s.step_no, s.approver_id, s.role_id, s.decided_by, s.delegation_id, s.status,
                  s.activated_at, s.decided_at if s.status in ("APPROVED", "REJECTED") else None, s.comment)
                 for r in reqs for s in r.steps))
    loader.copy("leave_balance", ["employee_id", "leave_type_id", "year", "entitled_days", "used_days"],
                ((e, lt, y, ent, used) for (e, lt, y), (ent, used) in sorted(sim.balances.items())))
    loader.copy("software_license", ["product_id", "employee_id", "request_id", "start_date", "end_date", "unit_monthly_cost"],
                sim.licenses)
    loader.copy("reimbursement_payment", ["request_id", "amount_try", "paid_at", "paid_by", "bank_ref"], sim.payments)
    return sim


def receipts(reqs: list[Request], rng: random.Random):
    """Gönderilmiş masraflarda her kalemin fişi var; taslaklarda kalemlerin ~%60'ının. Gerçek görsel üretilmez."""
    mimes = [("image/jpeg", "jpg"), ("image/jpeg", "jpg"), ("image/png", "png"), ("application/pdf", "pdf")]
    for r in reqs:
        if r.rtype != "EXPENSE":
            continue
        for item_no, *_ in r.items:
            if r.status == "DRAFT" and rng.random() >= 0.6:
                continue
            mime, ext = rng.choice(mimes)
            name = f"{rng.getrandbits(128):032x}"
            yield (r.request_id, item_no, f"receipts/{r.created_at:%Y/%m}/{name}.{ext}", mime,
                   rng.randint(50_000, 950_000), hashlib.sha256(f"receipt-{r.request_id}-{item_no}".encode()).hexdigest(),
                   r.created_at + timedelta(minutes=1), r.status not in ("REJECTED", "CANCELLED"))
