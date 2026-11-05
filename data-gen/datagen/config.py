"""Bağlantı ve üretim ayarları.

Varsayılanlar Ata'nın yerel kurulumuna göredir: Docker'daki PostgreSQL,
Windows tarafında 127.0.0.1:15432 portundan açılır (backend/compose.override.yaml).
Hepsi ortam değişkenleriyle değiştirilebilir.
"""

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PASSWORD_FILE = REPO_ROOT / "backend" / ".db-password"


def _read_password() -> str:
    if "PGPASSWORD" in os.environ:
        return os.environ["PGPASSWORD"]
    if PASSWORD_FILE.exists():
        # PowerShell bazen sona CRLF ekler; ikisini de kırp.
        return PASSWORD_FILE.read_text(encoding="utf-8").strip("\r\n ")
    raise SystemExit(f"Parola bulunamadı: PGPASSWORD ayarla ya da {PASSWORD_FILE} dosyasını oluştur.")


@dataclass(frozen=True)
class Settings:
    host: str = field(default_factory=lambda: os.environ.get("PGHOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.environ.get("PGPORT", "15432")))
    dbname: str = field(default_factory=lambda: os.environ.get("PGDATABASE", "workdesk"))
    user: str = field(default_factory=lambda: os.environ.get("PGUSER", "postgres"))

    # Deterministik üretim: aynı seed -> aynı veri (rapordaki sayılar herkeste aynı çıkar).
    seed: int = 372

    # Tarih aralığı: DISTRIBUTIONS.md -> 2022-11-01 .. bugün (4 yıl). Kurlar birkaç gün önce başlar
    # ki 1 Kasım 2022 (Salı) harcamalarının da önceki iş günü kuru olsun.
    start: date = date(2022, 11, 1)
    rates_start: date = date(2022, 10, 25)
    end: date = field(default_factory=date.today)

    def dsn(self) -> str:
        return (
            f"host={self.host} port={self.port} dbname={self.dbname} "
            f"user={self.user} password={_read_password()} application_name=workdesk-datagen"
        )
