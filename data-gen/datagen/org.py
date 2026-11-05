"""Katman 2: organizasyon (çalışanlar, hesaplar, projeler, üyelikler, uygulama rolleri).

Kimlik düzeni db/perf/gen_perf_data.sql ile aynıdır (DISTRIBUTIONS.md buna dayanır):
  1..20    departman başkanları (çalışan i, departman i'nin başkanı)
  21..120  takım liderleri
  121..    çalışanlar (%4'ü pasif)
Demo hesapları (db/README.md: mert.kaya, kerem.aydin, ...) bu yapının içine yerleştirilir; parola seed ile aynıdır.
"""

import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from faker import Faker

from .catalog import DEPARTMENTS
from .config import Settings
from .db import Loader

EMPLOYEES = 1500
HEADS = range(1, 21)
LEADS = range(21, 121)

# 'workdesk-demo-2026' için bcrypt özeti (seed_minimal.sql ile aynı; yalnızca yerel geliştirme).
DEMO_PASSWORD_HASH = "$2a$12$hxosWEgFc1ZKYdQnmXKaYu6kVzQZdzZ7RlwU4jqqnEk8fULuFhNTu"

# Departman ağırlıkları (Engineering alt birimleri ağır): gen_perf_data.sql ile aynı.
DEPT_WEIGHTS = {1: 40, 2: 50, 3: 40, 4: 30, 5: 80, 6: 70, 7: 50, 8: 90, 9: 20, 10: 60, 11: 70, 12: 40,
                13: 260, 14: 150, 15: 130, 16: 90, 17: 60, 18: 30, 19: 20, 20: 60}

FIRST_NAMES = [
    "Ahmet", "Mehmet", "Mustafa", "Ali", "Hasan", "Hüseyin", "İbrahim", "Emre", "Burak", "Can", "Kerem", "Murat",
    "Oğuz", "Serkan", "Onur", "Tolga", "Volkan", "Barış", "Cem", "Arda", "Kaan", "Mert", "Efe", "Yusuf", "Ömer",
    "Furkan", "Berk", "Eren", "Doruk", "Selim", "Kemal", "Tuna", "Utku", "Batuhan", "Alper", "Gökhan", "Sinan",
    "Uğur", "Erkan", "Taylan", "Deniz", "Ege", "Umut", "Ozan", "Koray", "Halil", "Emir", "Yiğit", "Anıl", "Çağrı",
    "Ayşe", "Fatma", "Zeynep", "Elif", "Merve", "Esra", "Selin", "Büşra", "Ceren", "Gamze", "Pınar", "Derya",
    "Seda", "Aslı", "Gizem", "İrem", "Yağmur", "Naz", "Dilara", "Ece", "Defne", "Aylin", "Buse", "Damla", "Ezgi",
    "Melis", "Nazlı", "Sena", "Tuğba", "Özge", "Şeyma", "Hande", "Ebru", "Duygu", "Burcu", "Cansu", "Gül",
    "Hilal", "Kübra", "Nur", "Sibel", "Tuba", "Zehra", "Begüm", "Beril", "Didem", "Eylül", "İpek", "Simge", "Ilgın",
]

TR_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")

# Demo hesapları: (kullanıcı adı, ad, soyad, rol-yuvası). Yuva, hesabın organizasyondaki yerini belirler.
DEMO = [
    ("ayse.demir", "Ayşe", "Demir", "head_engineering"),
    ("kerem.aydin", "Kerem", "Aydın", "lead_backend"),
    ("mert.kaya", "Mert", "Kaya", "dev_backend"),
    ("aylin.celik", "Aylin", "Çelik", "dev_backend"),
    ("deniz.arslan", "Deniz", "Arslan", "dev_mobile"),
    ("selin.ozturk", "Selin", "Öztürk", "finance"),
    ("burak.yildiz", "Burak", "Yıldız", "finance"),
    ("can.ozkan", "Can", "Özkan", "admin"),
    ("elif.sahin", "Elif", "Şahin", "admin"),
    ("zeynep.koc", "Zeynep", "Koç", "hr"),
    ("hakan.polat", "Hakan", "Polat", "cafeteria"),
]

PROJECT_TOPICS = {
    1: ["Platform Modernizasyonu", "Mikroservis Geçişi"], 2: ["Bütçe Planlama Aracı", "Fatura Otomasyonu"],
    3: ["Kimlik Yönetimi", "Cihaz Envanteri"], 4: ["İşe Alım Portalı", "Performans Değerlendirme"],
    5: ["Tedarik Takibi", "Ofis Operasyonları"], 6: ["CRM Entegrasyonu", "Kurumsal Satış Paneli"],
    7: ["Kampanya Yönetimi", "Web Sitesi Yenileme"], 8: ["Müşteri Destek Portalı", "Memnuniyet Anketleri"],
    9: ["Sözleşme Arşivi", "KVKK Uyum"], 10: ["Ürün Yol Haritası", "Kullanıcı Araştırması"],
    11: ["Veri Ambarı", "Raporlama Platformu"], 12: ["SOC İzleme", "Sızma Testi Programı"],
    13: ["Ödeme Altyapısı API", "Bildirim Servisi", "Arama Servisi", "Kimlik Doğrulama Servisi"],
    14: ["Yönetim Paneli", "Tasarım Sistemi", "Müşteri Portalı"], 15: ["BEM Mobil", "Saha Uygulaması"],
    16: ["Test Otomasyonu", "Yük Testi Altyapısı"], 17: ["Kubernetes Geçişi", "Yedekleme Altyapısı"],
    18: ["Bordro Entegrasyonu"], 19: ["Aday Takip Sistemi"], 20: ["Telesatış Paneli"],
}


@dataclass
class Employee:
    employee_id: int
    first_name: str
    last_name: str
    username: str
    phone: str
    hire_date: date
    dept_id: int
    manager_id: int | None
    job_title_id: int
    employment_type: str
    is_active: bool


@dataclass
class Project:
    project_id: int
    code: str
    name: str
    dept_id: int
    lead_employee_id: int
    start_date: date
    end_date: date | None
    status: str


@dataclass
class Org:
    """Sonraki katmanların (talepler, onaylar) ihtiyaç duyduğu organizasyon bilgisi."""
    employees: dict[int, Employee] = field(default_factory=dict)
    projects: dict[int, Project] = field(default_factory=dict)
    memberships: list[tuple[int, int, date, date | None, str]] = field(default_factory=list)  # (proje, çalışan, katılım, ayrılış, rol)
    roles: dict[str, set[int]] = field(default_factory=dict)  # rol kodu -> çalışanlar
    demo: dict[str, int] = field(default_factory=dict)  # kullanıcı adı -> employee_id
    demo_project: int = 0  # Kerem'in projesi: Mert ve Aylin burada çalışır



def _random_date(rng: random.Random, start: date, end: date) -> date:
    return start + timedelta(days=rng.randint(0, (end - start).days))


def _username(first: str, last: str, taken: set[str]) -> str:
    base = f"{first}.{last}".lower().replace(" ", "").translate(TR_ASCII)
    name, n = base, 2
    while name in taken:
        name, n = f"{base}{n}", n + 1
    taken.add(name)
    return name


def build(settings: Settings, rng: random.Random, fake: Faker) -> Org:
    org = Org()
    depts, weights = list(DEPT_WEIGHTS), list(DEPT_WEIGHTS.values())
    period_start, today = settings.start, settings.end
    taken = {u for u, *_ in DEMO}

    # 1) Çalışanlar
    for eid in range(1, EMPLOYEES + 1):
        if eid in HEADS:
            dept, title, kind = eid, 7, "FULL_TIME"
        elif eid in LEADS:
            dept, title, kind = rng.choices(depts, weights)[0], 3, "FULL_TIME"
        else:
            dept = rng.choices(depts, weights)[0]
            kind = rng.choices(["FULL_TIME", "PART_TIME", "INTERN", "CONTRACTOR"], [70, 10, 10, 10])[0]
            title = 8 if kind == "INTERN" else rng.choice([1, 1, 1, 2, 2, 4, 4])
        senior = eid <= 120 or rng.random() < 0.88
        hired = (_random_date(rng, date(2012, 1, 1), period_start - timedelta(days=1)) if senior
                 else _random_date(rng, period_start, today - timedelta(days=120)))
        first, last = rng.choice(FIRST_NAMES), fake.last_name()
        for _ in range(5):  # aynı ad-soyad varsa önce başka soyad dene; olmazsa kullanıcı adına numara eklenir
            if f"{first}.{last}".lower().replace(" ", "").translate(TR_ASCII) not in taken:
                break
            last = fake.last_name()
        org.employees[eid] = Employee(
            eid, first, last, _username(first, last, taken), f"05{rng.randint(300000000, 559999999)}",
            hired, dept, None, title, kind, is_active=not (eid > 120 and rng.random() < 0.04),
        )

    # 2) Yöneticiler: başkanın yöneticisi yok; lider -> departman başkanı; çalışan -> aynı departmandan bir lider (yoksa başkan)
    leads_by_dept: dict[int, list[int]] = {}
    for eid in LEADS:
        leads_by_dept.setdefault(org.employees[eid].dept_id, []).append(eid)
    for e in org.employees.values():
        if e.employee_id in LEADS:
            e.manager_id = e.dept_id
        elif e.employee_id > 120:
            e.manager_id = rng.choice(leads_by_dept.get(e.dept_id, [e.dept_id]))

    # 3) Projeler (lider = departmanın takım liderlerinden biri; yoksa başkan)
    topics_used: dict[int, int] = {}
    for pid in range(1, 81):
        dept = rng.choices(depts, weights)[0]
        topics = PROJECT_TOPICS[dept]
        k = topics_used.get(dept, 0)
        topics_used[dept] = k + 1
        name = topics[k % len(topics)] + (f" {k // len(topics) + 1}" if k >= len(topics) else "")
        start = _random_date(rng, date(2022, 1, 1), date(2025, 4, 15))
        end, status = None, "ACTIVE"
        # Kapanan projeler % 10 = 3: DISTRIBUTIONS.md'deki yavaş (% 10 = 0) ve hiç reddedilmeyen (% 5 = 0) projeler aktif kalsın (Q7)
        if pid % 10 == 3 and start + timedelta(days=600) < today:
            end, status = start + timedelta(days=rng.randint(200, 600)), "CLOSED"
        lead = rng.choice(leads_by_dept.get(dept, [dept]))
        org.projects[pid] = Project(pid, f"PRJ-{pid:03d}", name, dept, lead, start, end, status)

    _place_demo_accounts(org, rng)

    # 4) Üyelikler: lider kendi projesinde 'Lead'; herkes departmanındaki bir aktif projede; %30'u ikinci bir projede
    active_by_dept: dict[int, list[int]] = {}
    for p in org.projects.values():
        if p.status == "ACTIVE":
            active_by_dept.setdefault(p.dept_id, []).append(p.project_id)
    member: set[tuple[int, int]] = set()

    def join(pid: int, eid: int, role: str) -> None:
        joined = max(org.employees[eid].hire_date, org.projects[pid].start_date)
        if (pid, eid) not in member and joined <= today:
            member.add((pid, eid))
            org.memberships.append((pid, eid, joined, org.projects[pid].end_date, role))  # kapanan projede üyelik biter

    for p in org.projects.values():
        join(p.project_id, p.lead_employee_id, "Lead")
    for username in ("mert.kaya", "aylin.celik"):
        join(org.demo_project, org.demo[username], "Backend Developer")
    for e in org.employees.values():
        options = active_by_dept.get(e.dept_id, [])
        if options:
            join(rng.choice(options), e.employee_id, "Member")
            if e.employee_id > 120 and rng.random() < 0.3:
                join(rng.choice(options), e.employee_id, "Member")

    # 5) Uygulama rolleri. Özel roller önce demo hesaplarına, sonra departmandaki en küçük kimliklere verilir.
    active = [e for e in org.employees.values() if e.is_active]

    def pick(role_depts: tuple[int, ...], count: int, demo_slot: str) -> set[int]:
        chosen = {org.demo[u] for u, *_, slot in DEMO if slot == demo_slot}
        for e in sorted(active, key=lambda x: x.employee_id):
            if len(chosen) >= count:
                break
            if e.dept_id in role_depts:
                chosen.add(e.employee_id)
        return chosen

    org.roles = {
        "EMPLOYEE": set(org.employees),
        "PROJECT_LEAD": {p.lead_employee_id for p in org.projects.values()},
        "DEPT_HEAD": set(HEADS),
        "HR": pick((4, 19), 4, "hr"),
        "FINANCE": pick((2, 18), 6, "finance"),
        "CAFETERIA": pick((5,), 2, "cafeteria"),
        "ADMIN": pick((3, 17), 5, "admin"),
    }
    return org


def _place_demo_accounts(org: Org, rng: random.Random) -> None:
    """Demo kullanıcı adlarını organizasyonda anlamlı yerlere koyar (demo senaryosu PROJE_PLANI §11)."""
    emp = org.employees
    pool = {  # yuva -> uygun adaylar (kimlik sırasıyla)
        "dev_backend": [e for e in emp.values() if e.employee_id > 120 and e.dept_id == 13 and e.is_active],
        "dev_mobile": [e for e in emp.values() if e.employee_id > 120 and e.dept_id == 15 and e.is_active],
        "finance": [e for e in emp.values() if e.employee_id > 20 and e.dept_id == 2 and e.is_active],
        "admin": [e for e in emp.values() if e.employee_id > 20 and e.dept_id == 3 and e.is_active],
        "hr": [e for e in emp.values() if e.employee_id > 20 and e.dept_id == 4 and e.is_active],
        "cafeteria": [e for e in emp.values() if e.employee_id > 20 and e.dept_id == 5 and e.is_active],
    }
    # Kerem: Backend Platform'daki ilk takım lideri ve onun ilk projesinin lideri.
    kerem = min(e.employee_id for e in emp.values() if e.employee_id in LEADS and e.dept_id == 13)
    kerem_project = min(p.project_id for p in org.projects.values() if p.dept_id == 13 and p.status == "ACTIVE")
    org.projects[kerem_project].lead_employee_id = kerem
    org.demo_project = kerem_project
    fixed = {"head_engineering": 1, "lead_backend": kerem}

    for username, first, last, slot in DEMO:
        eid = fixed.get(slot) or pool[slot].pop(0).employee_id
        e = emp[eid]
        e.first_name, e.last_name, e.username, e.is_active = first, last, username, True
        if slot == "dev_backend":  # Mert ve Aylin, Kerem'in ekibinde ve projesinde
            e.manager_id, e.employment_type, e.job_title_id = kerem, "FULL_TIME", 1
        org.demo[username] = eid
    emp[org.demo["mert.kaya"]].hire_date = date(2023, 2, 6)
    emp[org.demo["aylin.celik"]].hire_date = date(2024, 3, 4)


def load(loader: Loader, settings: Settings, rng: random.Random, fake: Faker) -> Org:
    print("== Katman 2: organizasyon")
    org = build(settings, rng, fake)
    now = datetime.combine(settings.end, datetime.min.time(), tzinfo=timezone.utc)

    loader.copy("employee", ["employee_id", "first_name", "last_name", "email", "phone", "hire_date", "dept_id",
                             "manager_id", "job_title_id", "employment_type", "is_active"],
                ((e.employee_id, e.first_name, e.last_name, f"{e.username}@bem.com.tr", e.phone, e.hire_date,
                  e.dept_id, e.manager_id, e.job_title_id, e.employment_type, e.is_active)
                 for e in org.employees.values()))
    loader.execute("UPDATE department SET head_employee_id = dept_id")  # döngüsel FK: başkanlar çalışanlardan sonra

    loader.copy("user_account", ["employee_id", "username", "password_hash", "last_login_at"],
                ((e.employee_id, e.username, DEMO_PASSWORD_HASH,
                  now - timedelta(minutes=rng.randint(10, 30 * 24 * 60)) if e.is_active and rng.random() < 0.8 else None)
                 for e in org.employees.values()))
    loader.copy("project", ["project_id", "code", "name", "dept_id", "lead_employee_id", "start_date", "end_date", "status"],
                ((p.project_id, p.code, p.name, p.dept_id, p.lead_employee_id, p.start_date, p.end_date, p.status)
                 for p in org.projects.values()))
    loader.copy("project_member", ["project_id", "employee_id", "joined_at", "left_at", "role_in_project"], org.memberships)

    role_ids = {code: i for i, code in enumerate(
        ["EMPLOYEE", "PROJECT_LEAD", "DEPT_HEAD", "HR", "FINANCE", "CAFETERIA", "ADMIN"], 1)}
    loader.copy("employee_role", ["employee_id", "role_id"],
                ((eid, role_ids[code]) for code, members in org.roles.items() for eid in sorted(members)))
    return org
