import pytest
from fastapi import HTTPException

from workdesk.config import Settings
from workdesk.db import Database


class Cursor:
    description = [("name",), ("rolsuper",), ("rolbypassrls",)]
    rowcount = 0

    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, params):
        self.connection.calls.append((sql, params))
        return self

    def fetchall(self):
        return [(self.connection.role, False, False)]

    def close(self):
        pass


class Connection:
    def __init__(self, role="workdesk_app"):
        self.role, self.calls = role, []
        self.commits, self.rollbacks, self.closed = 0, 0, False

    def cursor(self):
        return Cursor(self)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True


def database(connection):
    return Database(
        Settings(odbc_app="test-dsn", pool_size=1, pool_timeout=0.01, _env_file=None),
        connect=lambda *args, **kwargs: connection,
    )


def test_commit_rollback_and_clean_reuse():
    conn = Connection()
    db = database(conn)
    with db.transaction() as tx:
        assert tx.connection is conn
    assert conn.commits == 1 and conn.rollbacks == 2
    with pytest.raises(ValueError):
        with db.transaction() as tx:
            raise ValueError("fail after writes")
    assert conn.commits == 1 and conn.rollbacks == 4
    with db.transaction() as tx:
        assert tx.connection is conn
    assert conn.commits == 2
    db.close()
    assert conn.closed


def test_commit_failure_rolls_back():
    conn = Connection()

    def fail():
        raise RuntimeError("commit failed")

    conn.commit = fail
    with pytest.raises(RuntimeError):
        with database(conn).transaction():
            pass
    assert conn.rollbacks >= 2


def test_pool_cannot_use_migration_role():
    conn = Connection("workdesk_admin")
    with pytest.raises(HTTPException) as error:
        with database(conn).transaction():
            pass
    assert error.value.status_code == 503 and conn.closed


def test_unconfigured_service_has_no_app_fallback():
    db = database(Connection())
    with pytest.raises(HTTPException) as error:
        with db.transaction("finance"):
            pass
    assert error.value.status_code == 503


def test_bounded_pool_times_out_instead_of_sharing_transaction():
    db = database(Connection())
    with db.transaction():
        with pytest.raises(HTTPException):
            with db.transaction():
                pass


def test_odbc_preserves_timezone_offsets():
    from datetime import datetime

    from workdesk.db import Session

    value = datetime.fromisoformat("2026-10-30T09:00:00+03:00")
    assert Session.parameters((value, 1)) == ("2026-10-30T09:00:00+03:00", 1)


def test_connection_uses_real_booleans_and_server_side_statement_timeout():
    seen = []
    conn = Connection()

    def connect(dsn, **kwargs):
        seen.append(dsn)
        return conn

    from workdesk.db import Pool

    pool = Pool("DRIVER={x};UID=workdesk_app", 1, 0.1, "app", connect)
    pool.release(pool.acquire())
    # psqlODBC BoolsAsChar=1 would return '0' (truthy) for rolsuper and break API booleans.
    assert seen == ["DRIVER={x};UID=workdesk_app;BoolsAsChar=0"]
    assert any("statement_timeout" in sql for sql, _ in conn.calls)
    assert not hasattr(conn, "timeout")  # psqlODBC rejects SQL_ATTR_CONNECTION_TIMEOUT (HY092)
    # An explicit operator choice is respected.
    pool = Pool("DRIVER={x};BoolsAsChar=0", 1, 0.1, "app", connect)
    pool.release(pool.acquire())
    assert seen[-1] == "DRIVER={x};BoolsAsChar=0"


def test_naive_odbc_timestamps_get_the_company_offset_back():
    from datetime import date, datetime
    from zoneinfo import ZoneInfo

    from workdesk.db import Session

    session = Session(None, ZoneInfo("Europe/Istanbul"))
    assert session.aware(datetime(2026, 12, 1, 9, 0)).isoformat() == "2026-12-01T09:00:00+03:00"
    assert session.aware(date(2026, 12, 1)) == date(2026, 12, 1)
    assert session.aware("2026-12-01") == "2026-12-01"
