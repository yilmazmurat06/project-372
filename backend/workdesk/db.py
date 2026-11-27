"""Bounded, per-service ODBC pools. One transaction owns one connection."""

from contextlib import contextmanager
from datetime import datetime
from queue import Empty, LifoQueue
from threading import BoundedSemaphore
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from .config import POOLS


class Session:
    def __init__(self, connection, zone=None):
        self.connection = connection
        self.zone = zone

    def all(self, sql, *params):
        cursor = self.connection.cursor()
        try:
            cursor.execute(sql, self.parameters(params))
            if cursor.description is None:  # psqlODBC: satır döndürmeyen UPDATE ... RETURNING
                return []
            columns = [column[0] for column in cursor.description]
            return [dict(zip(columns, map(self.aware, row))) for row in cursor.fetchall()]
        finally:
            cursor.close()

    def one(self, sql, *params):
        rows = self.all(sql, *params)
        return rows[0] if rows else None

    def execute(self, sql, *params):
        cursor = self.connection.cursor()
        try:
            cursor.execute(sql, self.parameters(params))
            return cursor.rowcount
        finally:
            cursor.close()

    def aware(self, value):
        # ODBC, TIMESTAMPTZ'yi oturum saat diliminde ofsetsiz döndürür; ofseti geri eklenmezse yanıtı alan
        # tarayıcı saati kendi dilimine göre yorumlar.
        if self.zone and isinstance(value, datetime) and value.tzinfo is None:
            return value.replace(tzinfo=self.zone)
        return value

    @staticmethod
    def parameters(params):
        # ODBC SQL_TIMESTAMP drops tzinfo. ISO text preserves the offset for TIMESTAMPTZ.
        return tuple(
            value.isoformat() if isinstance(value, datetime) and value.tzinfo else value for value in params
        )


class Pool:
    def __init__(self, dsn, size, timeout, role, connect=None, timezone="Europe/Istanbul"):
        # psqlODBC varsayılanı BoolsAsChar=1: boolean kolonlar '0'/'1' metni döner ('0' truthy olur; rolsuper kontrolü ve
        # API yanıtları bozulur). Gerçek bool için BoolsAsChar=0 zorunlu.
        if dsn and "boolsaschar" not in dsn.lower():
            dsn = dsn.rstrip(";") + ";BoolsAsChar=0"
        self.dsn, self.timeout, self.role = dsn, timeout, role
        self.idle = LifoQueue(maxsize=size)
        self.slots = BoundedSemaphore(size)
        self.connect = connect
        self.zone = ZoneInfo(timezone)  # geçersiz ad açılışta hata verir (aşağıda SQL metnine girer)

    def acquire(self):
        if not self.dsn:
            raise HTTPException(503, f"{self.role} ODBC bağlantısı yapılandırılmamış.")
        if not self.slots.acquire(timeout=self.timeout):
            raise HTTPException(503, "Veritabanı bağlantı havuzu dolu.")
        try:
            try:
                return self.idle.get_nowait()
            except Empty:
                connect = self.connect
                if connect is None:
                    import pyodbc

                    pyodbc.pooling = False  # This module owns connection lifecycle.
                    connect = pyodbc.connect
                connection = connect(self.dsn, autocommit=False, timeout=10)
                try:
                    identity = Session(connection).one(
                        "SELECT current_user AS name, rolsuper, rolbypassrls "
                        "FROM pg_roles WHERE rolname = current_user"
                    )
                    if (
                        not identity
                        or identity["name"] != f"workdesk_{self.role}"
                        or identity["rolsuper"]
                        or identity["rolbypassrls"]
                    ):
                        raise HTTPException(
                            503, "ODBC bağlantısı beklenen sınırlı servis rolünü kullanmıyor."
                        )
                    # psqlODBC SQL_ATTR_CONNECTION_TIMEOUT'u desteklemez (HY092); sorgu süresi sunucu tarafında sınırlanır.
                    connection.rollback()
                    connection.autocommit = (
                        True  # oturum ayarı transaction dışında yapılır; sonraki rollback geri almaz
                    )
                    Session(connection).execute("SET statement_timeout = 30000")
                    Session(connection).execute(f"SET TIME ZONE '{self.zone.key}'")
                    connection.autocommit = False
                    return connection
                except BaseException:
                    connection.close()
                    raise
        except BaseException:
            self.slots.release()
            raise

    def release(self, connection, broken=False):
        try:
            if broken:
                connection.close()
            else:
                self.idle.put_nowait(connection)
        finally:
            self.slots.release()

    def close(self):
        while not self.idle.empty():
            self.idle.get_nowait().close()


class Database:
    def __init__(self, settings, connect=None):
        self.pools = {
            name: Pool(
                getattr(settings, f"odbc_{name}").get_secret_value(),
                settings.pool_size,
                settings.pool_timeout,
                name,
                connect,
                settings.timezone,
            )
            for name in POOLS
        }

    @contextmanager
    def transaction(self, pool="app"):
        selected = self.pools[pool]  # Only server-owned literals reach here.
        connection = selected.acquire()
        broken = False
        try:
            # pyodbc autocommit=False starts the transaction on the first statement.
            yield Session(connection, selected.zone)
            connection.commit()
        except BaseException:
            try:
                connection.rollback()
            except Exception:
                broken = True
            raise
        finally:
            if not broken:
                try:
                    connection.rollback()  # No transaction leaks into the next request.
                except Exception:
                    broken = True
            selected.release(connection, broken)

    def close(self):
        for pool in self.pools.values():
            pool.close()
