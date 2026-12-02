"""Test-only SQL harness; NOT a runtime DB or a substitute for PostgreSQL integration.

Uses the existing DDL's tables, stripping PostgreSQL-only exclusion constraints.
Exercises real SQL writes/rollback and HTTP flows without installing any service.
It cannot verify ODBC, GRANT, pgvector, row locking or exclusion constraints.
"""

import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from fastapi import HTTPException


def sqlite_schema():
    source = (Path(__file__).parents[2] / "db/schema.sql").read_text()
    source = re.sub(r"--[^\n]*", "", source)
    statements = []
    for name, body in re.findall(r"CREATE TABLE (\w+) \((.*?)\n\);", source, re.S):
        # Split top-level declarations, respecting nested CHECK/type expressions.
        parts, depth, start, quoted = [], 0, 0, False
        for index, char in enumerate(body):
            if char == "'":
                quoted = not quoted
            elif not quoted:
                depth += (char == "(") - (char == ")")
                if char == "," and depth == 0:
                    parts.append(body[start:index])
                    start = index + 1
        parts.append(body[start:])
        body = ",".join(p for p in parts if not p.strip().startswith("EXCLUDE"))
        body = re.sub(r"\b(?:BIGSERIAL|SERIAL) PRIMARY KEY", "INTEGER PRIMARY KEY", body)
        body = re.sub(r"\bnow\(\)", "CURRENT_TIMESTAMP", body)
        statements.append(f"CREATE TABLE {name} ({body});")
    return "\n".join(statements)


class SQLiteSession:
    def __init__(self, connection):
        self.connection = connection

    def query(self, sql, params):
        sql = sql.replace(" FOR UPDATE", "").replace(" FOR SHARE", "").replace("now()", "CURRENT_TIMESTAMP")
        sql = sql.replace("CURRENT_DATE", "date('now','localtime')")
        sql = sql.replace(" ILIKE ", " LIKE ")  # ASCII case folding for directory test fixtures
        sql = sql.replace("json_agg(", "json_group_array(")
        # The SELECTs in this harness don't exercise reporting or vector operators.
        return self.connection.execute(
            sql,
            tuple(
                value.isoformat()
                if isinstance(value, (date, datetime))
                else str(value)
                if isinstance(value, Decimal)
                else value
                for value in params
            ),
        )

    def all(self, sql, *params):
        return [self.row(row) for row in self.query(sql, params).fetchall()]

    def one(self, sql, *params):
        row = self.query(sql, params).fetchone()
        return self.row(row) if row else None

    @staticmethod
    def row(row):
        # Match pyodbc's DATE values instead of SQLite's default text representation.
        result = dict(row)
        for key in ("today", "menu_date", "spent_on", "start_date", "end_date", "effective_date"):
            if isinstance(result.get(key), str):
                result[key] = date.fromisoformat(result[key])
        return result

    def execute(self, sql, *params):
        return self.query(sql, params).rowcount


class SQLiteDatabase:
    def __init__(self):
        self.connection = sqlite3.connect(":memory:", check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.create_function("pg_advisory_xact_lock", 2, lambda *_: None)
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.connection.executescript(sqlite_schema())
        # schema.sql'deki kısmi UNIQUE indeks (CREATE TABLE dışında olduğu için ayrıca kurulur).
        self.connection.execute("CREATE UNIQUE INDEX uq_receipt_sha256_active ON receipt_file(sha256) WHERE is_active")
        self.session = SQLiteSession(self.connection)
        self.pools_used = []

    @contextmanager
    def transaction(self, pool="app"):
        self.pools_used.append(pool)
        self.connection.execute("BEGIN")
        try:
            yield self.session
            self.connection.commit()
        except sqlite3.IntegrityError as exc:
            self.connection.rollback()
            raise HTTPException(409, "Test DB constraint conflict") from exc
        except BaseException:
            self.connection.rollback()
            raise

    def close(self):
        self.connection.close()
