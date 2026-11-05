"""WorkDesk sentetik veri üretici ve toplu yükleyici.

Kullanım (data-gen klasöründen):
    python -m datagen --reset          # tabloları boşalt, baştan üret ve COPY ile yükle
    python -m datagen --reset --dry    # aynı, ama sonunda ROLLBACK (deneme)

Bütün yükleme tek transaction'dır: bir hata olursa hiçbir satır kalmaz.
"""

import argparse
import random
import time

import psycopg
from faker import Faker

from . import assistant, cafeteria, catalog, events, org, requests
from .config import Settings
from .db import Loader, tr_int


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m datagen", description=__doc__.splitlines()[0])
    parser.add_argument("--reset", action="store_true", help="yüklemeden önce bütün tabloları boşalt")
    parser.add_argument("--dry", action="store_true", help="sonda COMMIT yerine ROLLBACK yap")
    args = parser.parse_args()

    settings = Settings()
    rng = random.Random(settings.seed)

    print(f"Bağlanılıyor: {settings.host}:{settings.port}/{settings.dbname}  ({settings.start} → {settings.end})")
    started = time.perf_counter()
    with psycopg.connect(settings.dsn()) as conn:
        loader = Loader(conn)
        if args.reset:
            loader.reset()
        else:
            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM app_role")
                if cur.fetchone()[0]:
                    raise SystemExit("Veritabanı boş değil. Baştan yüklemek için --reset kullan.")

        loader.set_triggers(False)
        fake = Faker("tr_TR")
        fake.seed_instance(settings.seed)
        rates = catalog.load(loader, settings, rng)
        organization = org.load(loader, settings, rng, fake)
        sim = requests.load(loader, settings, rng, organization, rates)
        cafeteria.load(loader, settings, rng, organization)
        assistant.load(loader, settings, rng, organization)
        events.load(loader, rng, organization, sim)
        loader.fix_sequences()
        loader.set_triggers(True)

        if args.dry:
            conn.rollback()
            print("Deneme modu: ROLLBACK yapıldı, veritabanı değişmedi.")
        else:
            conn.commit()
            # Yeni yüklenen tabloların istatistikleri: yoksa planlayıcı kör kalır, checks.sql ve EXPLAIN ölçümleri yavaşlar.
            print("ANALYZE çalışıyor...")
            conn.autocommit = True
            conn.execute("ANALYZE")

    total_rows = sum(n for _, n, _ in loader.stats)
    elapsed = time.perf_counter() - started
    print(f"Toplam: {tr_int(total_rows)} satır, {elapsed:.1f} sn")


if __name__ == "__main__":
    main()
