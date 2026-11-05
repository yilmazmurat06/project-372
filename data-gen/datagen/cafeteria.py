"""Katman 5a: yemekhane menüleri ve puanları.

- Her gün, iki yemekhane, iki öğün (DISTRIBUTIONS.md: 4 yıl × 2 × 2). Menüler bugünden 7 gün sonrasına kadar
  vardır, böylece arayüzün "haftalık menü" ekranı dolu görünür; puan yalnızca geçmiş öğünlere verilir.
- Her menüde 5 yemek: çorba, ana yemek, yardımcı, salata/meze, tatlı/içecek.
- Q5: dish_id % 9 = 0 olan yemeklerin puanı son 4 haftada doğrusal olarak ≈ 1,8 puan düşer.
"""

import random
from datetime import date, datetime, time, timedelta

from .catalog import DISHES
from .config import Settings
from .db import Loader
from .org import Org
from .requests import TR

MENU_SLOTS = [("Çorba",), ("Ana Yemek",), ("Yardımcı",), ("Salata", "Meze"), ("Tatlı", "İçecek")]
RATINGS_PER_ITEM = (6, 14)  # her (menü, yemek) için puan veren kişi sayısı aralığı; ortalama ≈ 10
DROP_DAYS, DROP_POINTS = 28, 1.8
COMMENTS = {
    1: ["Soğuktu", "Çok tuzluydu", "Porsiyon küçüktü", "Bayattı"],
    2: ["Pek beğenmedim", "Biraz yağlıydı", "Tadı eksikti"],
    3: ["Fena değil", "Ortalama"],
    4: ["Güzeldi", "Lezzetliydi", "Porsiyon iyiydi"],
    5: ["Harika!", "Yine yapılsın", "Çok beğendim", "Ellerinize sağlık"],
}


def load(loader: Loader, settings: Settings, rng: random.Random, org: Org) -> None:
    print("== Katman 5a: yemekhane")
    by_slot = [[i for i, d in enumerate(DISHES, 1) if d[1] in cats] for cats in MENU_SLOTS]
    quality = {i: rng.uniform(3.0, 4.4) for i in range(1, len(DISHES) + 1)}  # yemeğin genel beğenisi
    last_menu = settings.end + timedelta(days=7)

    menus, items = [], []
    menu_id, day = 0, settings.start
    while day <= last_menu:
        for cafeteria in (1, 2):
            for period in ("LUNCH", "DINNER"):
                menu_id += 1
                menus.append((menu_id, cafeteria, day, period))
                items.extend((menu_id, rng.choice(slot)) for slot in by_slot)
        day += timedelta(days=1)
    loader.copy("daily_menu", ["menu_id", "cafeteria_id", "menu_date", "meal_period"], menus)
    loader.copy("menu_item", ["menu_id", "dish_id"], items)

    # Puanlar: o gün işe girmiş, aktif çalışanlar puanlar.
    eaters = sorted((e.hire_date, e.employee_id) for e in org.employees.values() if e.is_active)
    hires = [h for h, _ in eaters]
    menu_day = {m[0]: (m[2], m[3]) for m in menus}
    drop_start = settings.end - timedelta(days=DROP_DAYS)

    def ratings():
        import bisect
        for mid, dish in items:
            served, period = menu_day[mid]
            if served >= settings.end:
                continue  # bugünün ve geleceğin öğünleri henüz puanlanmadı
            k = bisect.bisect_right(hires, served)
            raters = rng.sample(range(k), min(k, rng.randint(*RATINGS_PER_ITEM)))
            mean = quality[dish]
            if dish % 9 == 0 and served > drop_start:
                mean -= DROP_POINTS * (served - drop_start).days / DROP_DAYS
            meal_time = time(12) if period == "LUNCH" else time(19)
            for idx in raters:
                score = max(1, min(5, round(rng.gauss(mean, 0.8))))
                comment = rng.choice(COMMENTS[score]) if rng.random() < 0.08 else None
                rated = datetime.combine(served, meal_time, TR) + timedelta(minutes=rng.randint(20, 240))
                yield eaters[idx][1], mid, dish, score, comment, rated

    loader.copy("meal_rating", ["employee_id", "menu_id", "dish_id", "rating", "comment", "rated_at"], ratings())
