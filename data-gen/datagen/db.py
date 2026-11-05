"""Veritabanı yardımcıları: COPY ile toplu yükleme, tetikleyici yönetimi, sıfırlama, sequence düzeltme."""

import time
from collections.abc import Iterable, Sequence

import psycopg
from psycopg import sql

def tr_int(n: int) -> str:
    """1234567 -> '1.234.567' (Türkçe binlik ayırıcı)."""
    return f"{n:,}".replace(",", ".")


# db/README.md "Toplu yükleme notları": satır tetikleyicileri COPY sırasında da çalışır.
# Yükleme boyunca kapatılır, sonra açılır ve db/checks.sql ile doğrulanır. FK/CHECK/UNIQUE/EXCLUDE açık kalır.
TRIGGER_TABLES = ("employee", "department", "request", "approval_step", "reimbursement_payment", "audit_log")


class Loader:
    """Tek bağlantı, tek transaction. Her tablo için satır sayısı ve süreyi kaydeder."""

    def __init__(self, conn: psycopg.Connection):
        self.conn = conn
        self.stats: list[tuple[str, int, float]] = []

    def copy(self, table: str, columns: Sequence[str], rows: Iterable[Sequence]) -> int:
        """COPY ... FROM STDIN ile yükler. rows bir üreteç olabilir; bellekte liste tutmak gerekmez."""
        stmt = sql.SQL("COPY {} ({}) FROM STDIN").format(
            sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, columns))
        )
        started = time.perf_counter()
        count = 0
        with self.conn.cursor() as cur, cur.copy(stmt) as cp:
            for row in rows:
                cp.write_row(row)
                count += 1
        elapsed = time.perf_counter() - started
        self.stats.append((table, count, elapsed))
        print(f"  {table:<22} {tr_int(count):>10} satır  {elapsed:7.2f} sn")
        return count

    def execute(self, query: str, params: Sequence | None = None) -> None:
        with self.conn.cursor() as cur:
            cur.execute(query, params)

    def set_triggers(self, enabled: bool) -> None:
        action = "ENABLE" if enabled else "DISABLE"
        for table in TRIGGER_TABLES:
            self.execute(f"ALTER TABLE {table} {action} TRIGGER USER")

    def reset(self) -> None:
        """Bütün tabloları boşaltır ve kimlik sayaçlarını sıfırlar (audit_log'un TRUNCATE yasağı geçici olarak kapanır)."""
        self.set_triggers(False)
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT string_agg(format('%I', table_name), ', ') FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
            )
            tables = cur.fetchone()[0]
            cur.execute(f"TRUNCATE {tables} RESTART IDENTITY CASCADE")
        self.set_triggers(True)

    def fix_sequences(self) -> None:
        """Kimlikleri kendimiz verdiğimiz için SERIAL sayaçlarını en büyük değerin ötesine taşı.

        Yapılmazsa backend'in ilk INSERT'ü 'duplicate key' hatası verir.
        """
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT table_name, column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND column_default LIKE 'nextval(%'"
            )
            for table, column in cur.fetchall():
                cur.execute(
                    sql.SQL(
                        "SELECT setval(pg_get_serial_sequence(%s, %s), COALESCE((SELECT max({c}) FROM {t}), 0) + 1, false)"
                    ).format(c=sql.Identifier(column), t=sql.Identifier(table)),
                    (table, column),
                )
