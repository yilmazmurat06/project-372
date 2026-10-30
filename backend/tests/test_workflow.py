from decimal import Decimal
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from workdesk.models import Decision, Payment
from workdesk.security import User
from workdesk.workflow import can_read, decide, expense_total, pay, role_target, step_authority

REQ = {
    "request_id": 1,
    "requester_id": 10,
    "request_type": "EXPENSE",
    "project_id": None,
    "status": "PENDING",
}
ROLE_STEP = {"step_no": 2, "approver_id": None, "approver_role_id": 5}
PERSON_STEP = {"step_no": 1, "approver_id": 20, "approver_role_id": None}


def user(employee_id=20, roles=()):
    return User(employee_id, frozenset(roles), 2)


def test_self_approval_denied_even_with_role():
    tx = Mock()
    assert step_authority(tx, user(10, {"FINANCE"}), REQ, ROLE_STEP) == (False, None)
    tx.one.assert_not_called()


def test_admin_cannot_override_finance_assignment():
    tx = Mock()
    tx.one.return_value = None
    assert step_authority(tx, user(20, {"ADMIN"}), REQ, ROLE_STEP) == (False, None)


def test_role_step_uses_current_membership_not_delegation():
    tx = Mock()
    tx.one.return_value = {"found": 1}
    assert step_authority(tx, user(), REQ, ROLE_STEP) == (True, None)
    assert len(tx.one.call_args_list) == 1
    assert "employee_role" in tx.one.call_args.args[0]


@pytest.mark.parametrize("delegation,expected", [(7, (True, 7)), (None, (False, None))])
def test_personal_delegation_is_checked_at_decision_time(delegation, expected):
    tx = Mock()
    tx.all.return_value = []
    tx.one.side_effect = [
        {"employee_id": 20},
        {"approver_kind": "PROJECT_LEAD"},
        {"manager_id": 20, "dept_id": 2},
        {"employee_id": 20},
        {"delegation_id": delegation} if delegation else None,
    ]
    assert step_authority(tx, user(30), REQ, PERSON_STEP) == expected
    sql, *params = tx.one.call_args.args
    assert "CURRENT_DATE BETWEEN start_date AND end_date" in sql
    assert params == [20, 30, "EXPENSE"]


def test_inactive_person_cannot_delegate_authority():
    tx = Mock()
    tx.one.return_value = None
    assert step_authority(tx, user(30), REQ, PERSON_STEP) == (False, None)


def test_unrelated_employee_cannot_read_other_request():
    tx = Mock()
    tx.all.return_value = []
    assert not can_read(tx, user(30), REQ)
    assert can_read(tx, user(10), REQ)


def test_unassigned_project_lead_cannot_read_request():
    tx = Mock()
    tx.all.return_value = [ROLE_STEP]
    tx.one.return_value = None
    assert not can_read(tx, user(30, {"PROJECT_LEAD"}), REQ)


@pytest.mark.parametrize("status", ["APPROVED", "REJECTED", "CANCELLED", "FULFILLED"])
def test_repeat_or_closed_decision_has_no_writes(status):
    tx = Mock()
    tx.one.side_effect = [{**REQ, "status": status}, {"employee_id": 20, "dept_id": 2}]
    tx.all.return_value = []
    with pytest.raises(HTTPException) as error:
        decide(tx, user(), 1, Decision(decision="APPROVED"))
    assert error.value.status_code == 409
    tx.execute.assert_not_called()


def test_duplicate_payment_has_no_writes():
    tx = Mock()
    tx.one.side_effect = [{"employee_id": 20, "dept_id": 2}, {**REQ, "status": "APPROVED"}, {"payment_id": 3}]
    tx.all.return_value = [{"code": "FINANCE"}]
    with pytest.raises(HTTPException) as error:
        pay(tx, user(20, {"FINANCE"}), 1, Payment(bank_ref="REF"))
    assert error.value.status_code == 409
    tx.execute.assert_not_called()


def test_revoked_finance_role_checked_inside_payment_transaction():
    tx = Mock()
    tx.one.return_value = {"employee_id": 20, "dept_id": 2}
    tx.all.return_value = []
    with pytest.raises(HTTPException) as error:
        pay(tx, user(20, {"FINANCE"}), 1, Payment(bank_ref="REF"))
    assert error.value.status_code == 403
    tx.execute.assert_not_called()


@pytest.mark.parametrize("items", [[], [{"file_id": None, "rate": 1}], [{"file_id": 1, "rate": None}]])
def test_incomplete_expenses_cannot_submit(items):
    tx = Mock()
    tx.all.return_value = items
    with pytest.raises(HTTPException) as error:
        expense_total(tx, 1)
    assert error.value.status_code == 409


def test_currency_total_uses_decimal_and_historical_rate():
    tx = Mock()
    tx.all.return_value = [
        {"file_id": 1, "rate": Decimal("39.412300"), "amount": Decimal("64.50")},
        {"file_id": 2, "rate": Decimal(1), "amount": Decimal("850.00")},
    ]
    assert expense_total(tx, 1) == Decimal("3392.09335000")
    assert "x.rate_date<=i.spent_on" in tx.all.call_args.args[0]


def test_no_approver_or_admin_fails_closed():
    tx = Mock()
    tx.one.side_effect = [{"role_id": 5}, {"role_id": 8}]
    tx.all.return_value = []
    with pytest.raises(HTTPException) as error:
        role_target(tx, "FINANCE", 10)
    assert error.value.status_code == 409


def test_last_expense_approval_closes_request_and_notifies_owner():
    tx = Mock()
    tx.one.side_effect = [REQ, {"employee_id": 20, "dept_id": 2}, ROLE_STEP, {"found": 1}, None]
    tx.all.return_value = [{"code": "FINANCE"}]
    assert decide(tx, user(20, {"FINANCE"}), 1, Decision(decision="APPROVED")) == {
        "request_id": 1,
        "status": "APPROVED",
    }
    writes = [call.args for call in tx.execute.call_args_list]
    assert any("decided_by_id=?" in call[0] and call[2] == 20 for call in writes)
    assert any("INSERT INTO notification" in call[0] and call[1] == 10 for call in writes)


def test_rejection_skips_remaining_steps_without_resource_effect():
    tx = Mock()
    tx.one.side_effect = [REQ, {"employee_id": 20, "dept_id": 2}, ROLE_STEP, {"found": 1}]
    tx.all.return_value = [{"code": "FINANCE"}]
    assert decide(tx, user(), 1, Decision(decision="REJECTED"))["status"] == "REJECTED"
    assert any("status='SKIPPED'" in call.args[0] for call in tx.execute.call_args_list)
    assert not any("workdesk_apply_request_effect" in call.args[0] for call in tx.one.call_args_list)


def test_resource_effect_failure_propagates_to_transaction_owner():
    tx = Mock()
    tx.one.side_effect = [
        {**REQ, "request_type": "LEAVE"},
        {"employee_id": 20, "dept_id": 2},
        ROLE_STEP,
        {"found": 1},
        None,
        RuntimeError("insufficient balance"),
    ]
    tx.all.return_value = [{"code": "FINANCE"}]
    with pytest.raises(RuntimeError, match="insufficient balance"):
        decide(tx, user(), 1, Decision(decision="APPROVED"))
    # No success state or notification is written after the failing effect.
    assert not any("UPDATE request SET status" in call.args[0] for call in tx.execute.call_args_list)
    assert not any("INSERT INTO notification" in call.args[0] for call in tx.execute.call_args_list)
