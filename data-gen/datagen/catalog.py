"""Katman 1: kataloglar ve sabit veriler.

Kimlikler (özellikle departmanlar) db/perf/gen_perf_data.sql ile aynıdır, çünkü
db/perf/DISTRIBUTIONS.md'deki kurallar bunlara dayanır (ör. departman 6 = Sales, masraf çarpanı 1,7).
"""

import random
from datetime import date, timedelta
from decimal import Decimal

from .config import Settings
from .db import Loader

APP_ROLES = ["EMPLOYEE", "PROJECT_LEAD", "DEPT_HEAD", "HR", "FINANCE", "CAFETERIA", "ADMIN"]  # role_id 1..7

JOB_TITLES = [  # (ad, seviye) -> job_title_id 1..8
    ("Software Engineer", 3), ("Senior Engineer", 4), ("Team Lead", 5), ("Specialist", 3),
    ("Manager", 6), ("Director", 7), ("Head of Department", 8), ("Intern", 1),
]

# dept_id: (ad, üst departman). 1..12 ana departman, 13..20 alt birim.
DEPARTMENTS = {
    1: ("Engineering", None), 2: ("Finance", None), 3: ("Information Technology", None),
    4: ("Human Resources", None), 5: ("Operations", None), 6: ("Sales", None), 7: ("Marketing", None),
    8: ("Customer Success", None), 9: ("Legal", None), 10: ("Product", None), 11: ("Data & Analytics", None),
    12: ("Security", None), 13: ("Backend Platform", 1), 14: ("Frontend", 1), 15: ("Mobile", 1),
    16: ("Quality Assurance", 1), 17: ("Infrastructure", 3), 18: ("Payroll", 2), 19: ("Recruiting", 4),
    20: ("Inside Sales", 6),
}

LEAVE_TYPES = [("Yıllık İzin", 14, True), ("Mazeret İzni", 3, True), ("Ücretsiz İzin", 0, False)]

EXPENSE_CATEGORIES = [  # (ad, kalem başına üst sınır TL)
    ("Yemek", 2500), ("Ulaşım", 5000), ("Konaklama", 10000), ("Eğitim", 15000),
    ("Yazılım/Abonelik", 3000), ("Temsil", 4000), ("Ofis Malzemesi", 1500), ("Diğer", 2000),
]

CURRENCIES = [("TRY", "Türk Lirası", "₺"), ("EUR", "Euro", "€"), ("USD", "ABD Doları", "$"), ("GBP", "İngiliz Sterlini", "£")]
# Kurların dönem başı ve dönem sonu değeri (TL); arası doğrusal eğilim + küçük rastgele yürüyüş.
RATE_PATH = {"EUR": (19.5, 39.4), "USD": (18.6, 36.0), "GBP": (22.5, 46.2)}

VEHICLES = [  # (marka, model, koltuk)
    ("Renault", "Megane", 5), ("Ford", "Tourneo Courier", 5), ("Toyota", "Corolla", 5), ("Fiat", "Egea", 5),
    ("Volkswagen", "Passat", 5), ("Ford", "Transit Custom", 8), ("Hyundai", "i20", 5), ("Dacia", "Duster", 5),
]

SOFTWARE = [  # (üretici, ürün, aylık koltuk fiyatı TL) — fiyatlar katalog fiyatıdır; atama anı fiyatı yıllar içinde artar (Q3)
    ("JetBrains", "IntelliJ IDEA Ultimate", 950), ("JetBrains", "PyCharm Professional", 450),
    ("JetBrains", "WebStorm", 400), ("JetBrains", "DataGrip", 450), ("JetBrains", "Rider", 720),
    ("GitHub", "Copilot Business", 720), ("GitHub", "Enterprise", 760), ("Anthropic", "Claude Team", 1100),
    ("OpenAI", "ChatGPT Team", 1100), ("Figma", "Professional", 560), ("Figma", "Organization", 1700),
    ("Atlassian", "Jira Software", 280), ("Atlassian", "Confluence", 220), ("Slack", "Business+", 480),
    ("Microsoft", "Microsoft 365 E3", 1400), ("Microsoft", "Visual Studio Enterprise", 2400),
    ("Adobe", "Creative Cloud", 2200), ("Adobe", "Acrobat Pro", 800), ("Datadog", "APM Pro", 1300),
    ("Postman", "Team", 560), ("Notion", "Plus", 360), ("Miro", "Business", 600), ("Zoom", "Business", 760),
    ("Docker", "Business", 870), ("Sentry", "Team", 950), ("Tableau", "Creator", 2700),
    ("1Password", "Business", 290), ("Canva", "Teams", 350), ("Grammarly", "Business", 540), ("Loom", "Business", 450),
]

APPROVAL_RULES = [  # (talep türü, adım, onaylayıcı türü, alt sınır TL) — ARA_RAPOR §6.2
    ("LEAVE", 1, "PROJECT_LEAD", None), ("LEAVE", 2, "DEPT_HEAD", None),
    ("EXPENSE", 1, "PROJECT_LEAD", None), ("EXPENSE", 2, "FINANCE", None), ("EXPENSE", 3, "DEPT_HEAD", 5000),
    ("SOFTWARE", 1, "PROJECT_LEAD", None), ("SOFTWARE", 2, "ADMIN", None), ("SOFTWARE", 3, "DEPT_HEAD", 1000),
    ("VEHICLE", 1, "PROJECT_LEAD", None), ("VEHICLE", 2, "ADMIN", None),
]

CAFETERIAS = [("Merkez Yemekhane", "Ankara, Kat -1"), ("Teknopark Yemekhane", "ODTÜ Teknokent")]

# AB'nin 14 zorunlu alerjen grubu (allergen_id 1..14)
ALLERGENS = ["Gluten", "Kabuklu deniz ürünleri", "Yumurta", "Balık", "Yer fıstığı", "Soya", "Süt",
             "Sert kabuklu yemişler", "Kereviz", "Hardal", "Susam", "Sülfit", "Acı bakla", "Yumuşakçalar"]
G, KD, YU, BA, YF, SO, SU, SK, KE, HA, SS, SL, AB, YM = range(1, 15)

DISHES = [  # (ad, kategori, kalori, vejetaryen, alerjenler)
    ("Mercimek Çorbası", "Çorba", 180, True, []), ("Ezogelin Çorbası", "Çorba", 190, True, [G]),
    ("Domates Çorbası", "Çorba", 150, True, [SU, G]), ("Tarhana Çorbası", "Çorba", 170, True, [G, SU]),
    ("Yayla Çorbası", "Çorba", 160, True, [SU, YU]), ("Tavuk Suyu Çorbası", "Çorba", 140, False, [KE]),
    ("Mantar Çorbası", "Çorba", 200, True, [SU, G]), ("Brokoli Çorbası", "Çorba", 150, True, [SU]),
    ("İzgara Köfte", "Ana Yemek", 520, False, [G, YU]), ("Tavuk Sote", "Ana Yemek", 430, False, []),
    ("Kuru Fasulye", "Ana Yemek", 380, True, []), ("Etli Nohut", "Ana Yemek", 450, False, []),
    ("Karnıyarık", "Ana Yemek", 480, False, []), ("Hamsi Tava", "Ana Yemek", 410, False, [BA, G]),
    ("Mantı", "Ana Yemek", 560, False, [G, YU, SU]), ("Fırın Tavuk", "Ana Yemek", 450, False, []),
    ("Izgara Somon", "Ana Yemek", 470, False, [BA]), ("Etli Türlü", "Ana Yemek", 420, False, [KE]),
    ("Hünkâr Beğendi", "Ana Yemek", 610, False, [SU, G]), ("Tas Kebabı", "Ana Yemek", 520, False, []),
    ("Sebzeli Güveç", "Ana Yemek", 330, True, [KE]), ("Mücver", "Ana Yemek", 350, True, [G, YU, SU]),
    ("Zeytinyağlı Taze Fasulye", "Ana Yemek", 260, True, []), ("İmam Bayıldı", "Ana Yemek", 340, True, []),
    ("Kıymalı Ispanak", "Ana Yemek", 330, False, [SU]), ("Tavuk Şiş", "Ana Yemek", 440, False, [SU]),
    ("Sebzeli Makarna", "Ana Yemek", 480, True, [G]), ("Lazanya", "Ana Yemek", 640, False, [G, SU, YU]),
    ("Kalamar Tava", "Ana Yemek", 450, False, [YM, G]), ("Karides Güveç", "Ana Yemek", 400, False, [KD, SU]),
    ("Pirinç Pilavı", "Yardımcı", 320, True, [SU]), ("Bulgur Pilavı", "Yardımcı", 290, True, [G]),
    ("Spagetti", "Yardımcı", 380, True, [G]), ("Su Böreği", "Yardımcı", 450, True, [G, SU, YU]),
    ("Patates Püresi", "Yardımcı", 250, True, [SU]), ("Fırın Patates", "Yardımcı", 280, True, []),
    ("Sebze Kızartması", "Yardımcı", 300, True, []), ("Peynirli Pide", "Yardımcı", 520, True, [G, SU]),
    ("Mevsim Salata", "Salata", 90, True, []), ("Çoban Salata", "Salata", 80, True, []),
    ("Gavurdağı Salata", "Salata", 160, True, [SK]), ("Sezar Salata", "Salata", 330, False, [G, SU, YU, BA, HA]),
    ("Kısır", "Salata", 220, True, [G]), ("Rus Salatası", "Salata", 280, True, [YU, HA]),
    ("Cacık", "Meze", 90, True, [SU]), ("Humus", "Meze", 210, True, [SS]),
    ("Haydari", "Meze", 140, True, [SU]), ("Acılı Ezme", "Meze", 70, True, []),
    ("Sütlaç", "Tatlı", 280, True, [SU]), ("Baklava", "Tatlı", 430, True, [G, SK, SU]),
    ("Revani", "Tatlı", 380, True, [G, YU, SU]), ("Kemalpaşa", "Tatlı", 360, True, [G, SU]),
    ("Kazandibi", "Tatlı", 300, True, [SU]), ("Aşure", "Tatlı", 290, True, [SK, G]),
    ("Meyve Tabağı", "Tatlı", 110, True, []), ("Fırın Sütlaç", "Tatlı", 300, True, [SU]),
    ("Ayran", "İçecek", 70, True, [SU]), ("Şalgam", "İçecek", 25, True, []),
    ("Limonata", "İçecek", 120, True, []), ("Taze Portakal Suyu", "İçecek", 110, True, []),
]


def business_days(start: date, end: date):
    day = start
    while day <= end:
        if day.isoweekday() < 6:
            yield day
        day += timedelta(days=1)


def exchange_rates(settings: Settings, rng: random.Random):
    """Her döviz için iş günü kuru: dönem başından sonuna doğrusal eğilim + ortalamaya dönen küçük sapma."""
    days = list(business_days(settings.rates_start, settings.end))
    span = max(1, (days[-1] - days[0]).days)
    for code, (first, last) in RATE_PATH.items():
        drift = 0.0
        for day in days:
            trend = first + (last - first) * (day - days[0]).days / span
            drift = drift * 0.9 + rng.gauss(0, trend * 0.004)  # günlük ≈ %0,4 oynaklık
            yield code, day, Decimal(f"{trend + drift:.6f}")


def load(loader: Loader, settings: Settings, rng: random.Random) -> dict[str, list[tuple[date, Decimal]]]:
    """Katalogları yükler; sonraki katmanlar için kurları döndürür (döviz -> tarih sıralı (gün, kur))."""
    print("== Katman 1: kataloglar")
    loader.copy("app_role", ["role_id", "code"], enumerate(APP_ROLES, 1))
    loader.copy("job_title", ["job_title_id", "name", "level"], ((i, n, lv) for i, (n, lv) in enumerate(JOB_TITLES, 1)))
    # Başkanlar (head_employee_id) çalışanlar yüklendikten sonra UPDATE ile atanır: department <-> employee döngüsel FK.
    # Üst departmanlar önce gelir (1..12), sonra alt birimler: parent_dept_id FK'si satır anında kontrol edilir.
    loader.copy("department", ["dept_id", "name", "parent_dept_id"],
                ((d, n, p) for d, (n, p) in sorted(DEPARTMENTS.items(), key=lambda kv: (kv[1][1] is not None, kv[0]))))
    loader.copy("leave_type", ["leave_type_id", "name", "annual_quota", "is_paid"],
                ((i, *t) for i, t in enumerate(LEAVE_TYPES, 1)))
    loader.copy("expense_category", ["category_id", "name", "max_per_item"],
                ((i, n, Decimal(m)) for i, (n, m) in enumerate(EXPENSE_CATEGORIES, 1)))
    loader.copy("currency", ["currency_code", "name", "symbol"], CURRENCIES)
    rate_rows = list(exchange_rates(settings, rng))
    loader.copy("exchange_rate", ["currency_code", "rate_date", "rate_to_try"], rate_rows)
    rates: dict[str, list[tuple[date, Decimal]]] = {}
    for code, day, rate in rate_rows:
        rates.setdefault(code, []).append((day, rate))

    vehicles = []
    for v in range(1, 31):
        brand, model, seats = VEHICLES[(v - 1) % len(VEHICLES)]
        status = "MAINTENANCE" if v % 15 == 0 else "RETIRED" if v == 29 else "AVAILABLE"
        vehicles.append((v, f"06 BEM {100 + v}", brand, model, seats, status))
    loader.copy("vehicle", ["vehicle_id", "plate", "brand", "model", "seats", "status"], vehicles)

    loader.copy("software_product", ["product_id", "vendor", "name", "license_model", "monthly_cost"],
                ((i, v, n, "PER_SEAT", Decimal(c)) for i, (v, n, c) in enumerate(SOFTWARE, 1)))
    loader.copy("approval_rule", ["rule_id", "request_type", "step_no", "approver_kind", "min_amount"],
                ((i, t, s, k, None if m is None else Decimal(m)) for i, (t, s, k, m) in enumerate(APPROVAL_RULES, 1)))

    loader.copy("cafeteria", ["cafeteria_id", "name", "location"], ((i, *c) for i, c in enumerate(CAFETERIAS, 1)))
    loader.copy("allergen", ["allergen_id", "name"], enumerate(ALLERGENS, 1))
    loader.copy("dish", ["dish_id", "name", "category", "calories", "is_vegetarian"],
                ((i, n, c, k, veg) for i, (n, c, k, veg, _) in enumerate(DISHES, 1)))
    loader.copy("dish_allergen", ["dish_id", "allergen_id"],
                ((i, a) for i, (*_, allergens) in enumerate(DISHES, 1) for a in allergens))
    return rates
