"""Opt-in tests against DB-owner-provisioned isolated database; no schema/role changes."""

import os
from uuid import uuid4

import pytest

from workdesk.config import Settings
from workdesk.db import Database

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("WORKDESK_INTEGRATION") != "1", reason="WORKDESK_INTEGRATION=1 and provisioned DB required"
    ),
]


@pytest.fixture
def db():
    database = Database(Settings())
    yield database
    database.close()


def test_real_odbc_rollback_and_reuse(db):
    marker = "test-" + uuid4().hex
    with db.transaction() as tx:
        employee = tx.one(
            "SELECT employee_id FROM employee WHERE is_active=TRUE ORDER BY employee_id LIMIT 1"
        )
    assert employee, "Isolated integration database needs at least one active fixture employee"
    with pytest.raises(RuntimeError):
        with db.transaction() as tx:
            tx.execute(
                "INSERT INTO notification(recipient_id,message) VALUES(?,?)", employee["employee_id"], marker
            )
            assert tx.one("SELECT notification_id FROM notification WHERE message=?", marker)
            raise RuntimeError("force rollback")
    with db.transaction() as tx:
        assert tx.one("SELECT notification_id FROM notification WHERE message=?", marker) is None


@pytest.mark.parametrize(
    "pool,statement",
    [
        ("app", "UPDATE employee_role SET role_id=role_id WHERE FALSE"),
        ("app", "UPDATE reimbursement_payment SET amount_try=amount_try WHERE FALSE"),
        ("app", "UPDATE leave_balance SET used_days=used_days WHERE FALSE"),
        ("reporting", "SELECT password_hash FROM user_account WHERE FALSE"),
        ("chatbot", "SELECT amount FROM expense_item WHERE FALSE"),
        ("app", "UPDATE audit_log SET action=action WHERE FALSE"),
        ("app", "DELETE FROM audit_log WHERE FALSE"),
    ],
)
def test_real_database_denies_forbidden_access(db, pool, statement):
    import pyodbc

    with pytest.raises(pyodbc.Error) as error:
        with db.transaction(pool) as tx:
            tx.execute(statement)
    assert "42501" in str(error.value) or "permission denied" in str(error.value).lower()


def test_required_workflow_function_exists(db):
    with db.transaction() as tx:
        row = tx.one(
            "SELECT to_regprocedure(?) AS function",
            "public.workdesk_apply_request_effect(bigint,integer,integer,boolean)",
        )
        assert row["function"] is not None
