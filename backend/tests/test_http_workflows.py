from datetime import date, timedelta
from io import BytesIO
from unittest.mock import Mock

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image
from sqlite_support import SQLiteDatabase

from workdesk.ai import Answer
from workdesk.config import Settings
from workdesk.main import create_app
from workdesk.security import hash_password


@pytest.fixture
def system(tmp_path):
    db = SQLiteDatabase()
    password = "test-password-123"
    hashed = hash_password(password)
    with db.transaction() as tx:
        tx.execute("INSERT INTO department(dept_id,name) VALUES(1,'Engineering')")
        tx.execute("INSERT INTO job_title(job_title_id,name,level) VALUES(1,'Engineer',1)")
        for employee in (20, 30, 10, 40):
            tx.execute(
                "INSERT INTO employee(employee_id,first_name,last_name,email,hire_date,dept_id,"
                "manager_id,job_title_id,employment_type) VALUES(?,?,?,?,?,1,?,1,'FULL_TIME')",
                employee,
                f"User{employee}",
                "Test",
                f"u{employee}@example.test",
                date.today(),
                20 if employee in (10, 40) else None,
            )
            tx.execute(
                "INSERT INTO user_account(employee_id,username,password_hash) VALUES(?,?,?)",
                employee,
                f"user{employee}",
                hashed,
            )
        tx.execute("INSERT INTO app_role(role_id,code) VALUES(5,'FINANCE')")
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(30,5)")
        tx.execute(
            "INSERT INTO approval_rule(request_type,step_no,approver_kind) VALUES('EXPENSE',1,'PROJECT_LEAD')"
        )
        tx.execute(
            "INSERT INTO approval_rule(request_type,step_no,approver_kind) VALUES('EXPENSE',2,'FINANCE')"
        )
        tx.execute("INSERT INTO currency(currency_code,name) VALUES('TRY','Lira')")
        tx.execute("INSERT INTO expense_category(category_id,name) VALUES(1,'Food')")
    settings = Settings(jwt_secret="test-only-secret-" * 4, storage_dir=tmp_path, _env_file=None)
    app = create_app(settings, db)
    with TestClient(app) as client:
        tokens = {}
        for employee in (10, 20, 30, 40):
            response = client.post("/auth/token", data={"username": f"user{employee}", "password": password})
            assert response.status_code == 200, response.text
            tokens[employee] = {"Authorization": "Bearer " + response.json()["access_token"]}
        yield client, db, tokens, settings


def image_bytes(color="red"):
    buf = BytesIO()
    Image.new("RGB", (8, 8), color).save(buf, "PNG")
    return buf.getvalue()


def test_directory_search_and_employee_details(system):
    client, db, tokens, _ = system
    with db.transaction() as tx:
        tx.execute("INSERT INTO app_role(role_id,code) VALUES(4,'HR'),(7,'ADMIN')")
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(20,4),(40,7)")
        tx.execute("UPDATE user_account SET username='a_b' WHERE employee_id=10")
        tx.execute("UPDATE employee SET first_name='Ada',last_name='Kaya' WHERE employee_id=10")

    def search(q):
        return client.get("/employees", params={"q": q}, headers=tokens[30]).json()

    public_fields = {
        "employee_id",
        "first_name",
        "last_name",
        "dept_id",
        "department_name",
        "job_title",
        "is_active",
    }
    for term in ("ada", "KAYA", "Ada Ka", "A_b"):
        (row,) = search(term)
        assert set(row) == public_fields
        assert (row["employee_id"], row["department_name"], row["job_title"]) == (
            10,
            "Engineering",
            "Engineer",
        )
    assert search("%") == []
    assert client.get("/employees?limit=51", headers=tokens[20]).status_code == 422
    assert len(client.get("/employees?limit=1", headers=tokens[20]).json()) == 1
    for path in (
        "/employees",
        "/employees/10",
        "/employees/10/leave-balances",
        "/projects",
        "/projects/1/members",
    ):
        assert client.get(path, headers=tokens[10]).status_code == 403
    assert client.get("/employees/10", headers=tokens[30]).status_code == 403
    hr = client.get("/employees/30", headers=tokens[20]).json()
    admin = client.get("/employees/30", headers=tokens[40]).json()
    for detail in (hr, admin):
        assert detail["roles"] == [{"role_id": 5, "code": "FINANCE"}]
        assert detail["has_account"] and detail["username"] == "user30" and detail["last_login_at"]
        assert "password_hash" not in detail
    assert hr["email"] == "u30@example.test" and "email" not in admin
    assert client.get("/employees/10/leave-balances", headers=tokens[40]).status_code == 403
    assert client.get("/employees/10/leave-balances", headers=tokens[20]).json() == []
    for path in ("/employees/999", "/employees/999/leave-balances"):
        assert client.get(path, headers=tokens[20]).status_code == 404
    with db.transaction() as tx:
        tx.execute("DELETE FROM user_account WHERE employee_id=10")
    detail = client.get("/employees/10", headers=tokens[20]).json()
    assert not detail["has_account"] and detail["username"] is None and detail["last_login_at"] is None
    assert search("Ada") == []
    with db.transaction() as tx:
        tx.execute("UPDATE employee SET is_active=FALSE WHERE employee_id=10")
    assert client.get("/employees?q=Ada", headers=tokens[20]).json() == []
    assert (
        client.get("/employees?q=Ada&include_inactive=true", headers=tokens[40]).json()[0]["employee_id"]
        == 10
    )


def test_personal_projects_match_request_eligibility_and_admin_sees_membership_history(system):
    client, db, tokens, _ = system
    today = date.today()
    yesterday, tomorrow = today - timedelta(days=1), today + timedelta(days=1)
    with db.transaction() as tx:
        tx.execute("INSERT INTO app_role(role_id,code) VALUES(7,'ADMIN')")
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(40,7)")
        for key, status, member, joined, left in (
            (1, "ACTIVE", 10, today, tomorrow),
            (2, "CLOSED", 10, yesterday, None),
            (3, "ON_HOLD", 10, yesterday, None),
            (4, "ACTIVE", 10, yesterday, today),
            (5, "ACTIVE", 10, tomorrow, None),
            (6, "ACTIVE", 20, yesterday, None),
        ):
            tx.execute(
                "INSERT INTO project(project_id,code,name,dept_id,lead_employee_id,start_date,status) "
                "VALUES(?,?,?,1,20,?,?)",
                key,
                f"P{key}",
                f"Project {key}",
                yesterday,
                status,
            )
            tx.execute(
                "INSERT INTO project_member(project_id,employee_id,joined_at,left_at,role_in_project) "
                "VALUES(?,?,?,?,'Developer')",
                key,
                member,
                joined,
                left,
            )
    profile = client.get("/me", headers=tokens[10]).json()
    assert (profile["first_name"], profile["last_name"], profile["department_name"]) == (
        "User10",
        "Test",
        "Engineering",
    )
    assert client.get("/me/projects", headers=tokens[10]).json() == [
        {"project_id": 1, "code": "P1", "name": "Project 1", "role_in_project": "Developer"}
    ]
    for key in range(1, 7):
        response = client.post(
            "/requests",
            headers=tokens[10],
            json={
                "request_type": "EXPENSE",
                "title": "Project expense",
                "project_id": key,
                "expense": {"business_purpose": "Customer visit"},
            },
        )
        assert response.status_code == (201 if key == 1 else 403)
    assert client.get("/projects?limit=1&offset=1", headers=tokens[40]).json()[0]["project_id"] == 2
    (member,) = client.get("/projects/4/members", headers=tokens[40]).json()
    assert member["employee_id"] == 10 and member["left_at"] == str(today)
    assert client.get("/projects/999/members", headers=tokens[40]).status_code == 404


def draft(client, token):
    response = client.post(
        "/requests",
        headers=token,
        json={"request_type": "EXPENSE", "title": "Lunch", "expense": {"business_purpose": "Customer visit"}},
    )
    assert response.status_code == 201, response.text
    return response.json()["request_id"]


def item(client, token, key, number=1):
    response = client.put(
        f"/requests/{key}/items/{number}",
        headers=token,
        json={"category_id": 1, "spent_on": date.today().isoformat(), "merchant": "Cafe", "amount": "100.00"},
    )
    assert response.status_code == 200, response.text


def receipt(client, token, key, number=1, color="red"):
    return client.put(
        f"/requests/{key}/items/{number}/receipt",
        headers=token,
        files={"file": ("receipt.png", image_bytes(color), "image/png")},
    )


def test_expense_http_lifecycle_without_ai_dependency(system):
    client, db, tokens, _ = system
    client.app.state.ai.post = Mock(side_effect=httpx.ConnectError("offline"))
    key = draft(client, tokens[10])
    item(client, tokens[10], key)
    assert client.post(f"/requests/{key}/submit", headers=tokens[10]).status_code == 409
    assert receipt(client, tokens[10], key).status_code == 200
    response = client.post(f"/requests/{key}/submit", headers=tokens[10])
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "PENDING"
    assert client.get("/approvals", headers=tokens[20]).json()["items"][0]["request_id"] == key
    assert client.get(f"/requests/{key}", headers=tokens[10]).json()["can_decide"] is False
    assert client.get(f"/requests/{key}", headers=tokens[20]).json()["can_decide"] is True
    assert (
        client.post(
            f"/requests/{key}/decision", headers=tokens[10], json={"decision": "APPROVED"}
        ).status_code
        == 403
    )
    first = client.post(f"/requests/{key}/decision", headers=tokens[20], json={"decision": "APPROVED"})
    assert first.json()["status"] == "PENDING", first.text
    # First approver cannot decide the newly activated finance step; the response says the step is already handled (409),
    # not "no authority" (403), because the same person was the approver of the earlier step.
    again = client.post(f"/requests/{key}/decision", headers=tokens[20], json={"decision": "APPROVED"})
    assert again.status_code == 409 and "zaten işlendi" in again.json()["detail"], again.text
    final = client.post(f"/requests/{key}/decision", headers=tokens[30], json={"decision": "APPROVED"})
    assert final.json()["status"] == "APPROVED", final.text
    paid = client.post(f"/requests/{key}/payment", headers=tokens[30], json={"bank_ref": "DEMO"})
    assert paid.status_code == 200, paid.text
    assert float(paid.json()["amount_try"]) == 100
    assert (
        client.post(f"/requests/{key}/payment", headers=tokens[30], json={"bank_ref": "AGAIN"}).status_code
        == 409
    )
    detail = client.get(f"/requests/{key}", headers=tokens[10]).json()
    assert detail["status"] == "FULFILLED"
    assert "ai_checks" not in detail
    assert len(detail["receipts"]) == 1
    assert len(client.get("/approvals/history", headers=tokens[20]).json()) == 1
    assert client.get("/approvals/history", headers=tokens[40]).json() == []
    with db.transaction() as tx:
        assert tx.one("SELECT COUNT(*) AS n FROM reimbursement_payment")["n"] == 1
    assert "finance" in db.pools_used
    client.app.state.ai.post.assert_not_called()


def test_receipt_replacement_duplicate_rollback_and_private_download(system):
    client, db, tokens, settings = system
    key = draft(client, tokens[10])
    item(client, tokens[10], key)
    first = receipt(client, tokens[10], key).json()["file_id"]
    old_files = set(settings.storage_dir.rglob("*.png"))
    replaced = receipt(client, tokens[10], key, color="blue")
    assert replaced.status_code == 200 and replaced.json()["file_id"] == first
    assert not any(path.exists() for path in old_files)
    assert client.get(f"/receipts/{first}", headers=tokens[40]).status_code == 404
    assert client.get(f"/receipts/{first}", headers=tokens[10]).content == image_bytes("blue")
    item(client, tokens[10], key, 2)
    assert receipt(client, tokens[10], key, 2, "red").status_code == 200
    before = set(settings.storage_dir.rglob("*.png"))
    duplicate = receipt(client, tokens[10], key, 1, "red")
    assert duplicate.status_code == 409
    assert set(settings.storage_dir.rglob("*.png")) == before
    assert client.get(f"/receipts/{first}", headers=tokens[10]).content == image_bytes("blue")
    with db.transaction() as tx:
        assert tx.one("SELECT COUNT(*) AS n FROM receipt_file")["n"] == 2


def test_missing_approver_rolls_back_submission_and_keeps_draft(system):
    client, db, tokens, _ = system
    key = draft(client, tokens[10])
    item(client, tokens[10], key)
    assert receipt(client, tokens[10], key).status_code == 200
    with db.transaction() as tx:
        tx.execute("DELETE FROM employee_role WHERE employee_id=30")
    result = client.post(f"/requests/{key}/submit", headers=tokens[10])
    assert result.status_code == 409
    with db.transaction() as tx:
        assert tx.one("SELECT status FROM request WHERE request_id=?", key)["status"] == "DRAFT"
        assert tx.one("SELECT COUNT(*) AS n FROM approval_step WHERE request_id=?", key)["n"] == 0


def test_bad_subtype_rolls_back_parent_request(system):
    client, db, tokens, _ = system
    response = client.post(
        "/requests",
        headers=tokens[10],
        json={
            "request_type": "SOFTWARE",
            "title": "Missing product",
            "software": {"product_id": 999, "seat_count": 1, "duration_months": 12},
        },
    )
    assert response.status_code == 409
    with db.transaction() as tx:
        assert tx.one("SELECT COUNT(*) AS n FROM request")["n"] == 0


RESOURCE_PAYLOADS = [
    (
        "LEAVE",
        {"leave": {"leave_type_id": 1, "start_date": str(date.today() + timedelta(days=1)),
                   "end_date": str(date.today() + timedelta(days=2)), "day_count": 2}},
        "APPROVED",
    ),
    ("SOFTWARE", {"software": {"product_id": 1, "seat_count": 2, "duration_months": 12}}, "FULFILLED"),
    (
        "VEHICLE",
        {
            "vehicle": {
                "start_at": f"{date.today() + timedelta(days=30)}T09:00:00+03:00",
                "end_at": f"{date.today() + timedelta(days=30)}T18:00:00+03:00",
                "destination": "Office",
            }
        },
        "APPROVED",
    ),
]


@pytest.mark.parametrize("kind,fields,status", RESOURCE_PAYLOADS)
def test_resource_workflows_against_db_function_contract(system, monkeypatch, kind, fields, status):
    """Only the external DB function is stubbed; HTTP, SQL and transaction code run normally."""
    client, db, tokens, _ = system
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO leave_type(leave_type_id,name,annual_quota,is_paid) VALUES(1,'Annual',14,TRUE)"
        )
        tx.execute(
            "INSERT INTO software_product(product_id,vendor,name,monthly_cost) VALUES(1,'Vendor','IDE',100)"
        )
        tx.execute("INSERT INTO vehicle(vehicle_id,plate) VALUES(1,'TEST-1')")
        tx.execute(
            "INSERT INTO approval_rule(request_type,step_no,approver_kind) VALUES(?,1,'PROJECT_LEAD')", kind
        )
        tx.execute(
            "INSERT INTO leave_balance(employee_id,leave_type_id,year,entitled_days) VALUES(10,1,?,14)",
            (date.today() + timedelta(days=1)).year,
        )
    response = client.post(
        "/requests", headers=tokens[10], json={"request_type": kind, "title": "Test", **fields}
    )
    assert response.status_code == 201, response.text
    key = response.json()["request_id"]
    assert client.post(f"/requests/{key}/submit", headers=tokens[10]).json()["status"] == "PENDING"
    calls = []
    original = db.session.one
    function_result = {"status": status}

    def contract(sql, *params):
        if "public.workdesk_apply_request_effect" in sql:
            calls.append(params)
            return {"status": "CANCELLED"} if params[-1] else function_result
        return original(sql, *params)

    monkeypatch.setattr(db.session, "one", contract)
    decision = {"decision": "APPROVED"}
    if kind == "VEHICLE":
        assert client.post(f"/requests/{key}/decision", headers=tokens[20], json=decision).status_code == 422
        assert client.get(f"/requests/{key}", headers=tokens[10]).json()["steps"][0]["status"] == "PENDING"
        decision["vehicle_id"] = 1
    # Wrong function return must roll back the already-written decision.
    function_result["status"] = "APPROVED" if kind == "SOFTWARE" else "FULFILLED"
    assert client.post(f"/requests/{key}/decision", headers=tokens[20], json=decision).status_code == 503
    assert client.get(f"/requests/{key}", headers=tokens[10]).json()["steps"][0]["status"] == "PENDING"
    function_result["status"] = status
    approved = client.post(f"/requests/{key}/decision", headers=tokens[20], json=decision)
    assert approved.json()["status"] == status, approved.text
    assert calls[-1] == (key, 20, 1 if kind == "VEHICLE" else None, False)
    assert client.post(f"/requests/{key}/decision", headers=tokens[20], json=decision).status_code == 409
    if kind == "LEAVE":
        cancelled = client.post(f"/requests/{key}/cancel", headers=tokens[10])
        assert cancelled.json()["status"] == "CANCELLED", cancelled.text
        assert calls[-1] == (key, 10, None, True)


def test_dashboard_is_scoped_to_current_employee(system):
    client, _, tokens, _ = system
    draft(client, tokens[10])
    own = client.get("/dashboard", headers=tokens[10])
    assert own.status_code == 200, own.text
    assert own.json()["requests_by_status"] == {"DRAFT": 1}
    other = client.get("/dashboard", headers=tokens[40])
    assert other.status_code == 200, other.text
    assert other.json()["requests_by_status"] == {}


def enable_policy_upload(db):
    with db.transaction() as tx:
        tx.execute("INSERT INTO app_role(role_id,code) VALUES(4,'HR')")
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(10,4)")


def test_policy_upload_cited_chat_and_private_history(system, monkeypatch):
    client, db, tokens, _ = system
    enable_policy_upload(db)
    provider = client.app.state.ai
    provider.embed = Mock(side_effect=lambda texts: [[0.1] * 768 for _ in texts])
    provider.generate = Mock(return_value=Answer(answer="Demo izin hakkı 14 gündür.", sources=[1]))
    uploaded = client.post(
        "/policies",
        headers=tokens[10],
        data={"title": "Demo İzin", "version": "1.0", "category": "HR", "effective_date": "2026-01-01"},
        files={"file": ("policy.txt", "Demo izin hakkı 14 gündür.".encode(), "text/plain")},
    )
    assert uploaded.status_code == 200, uploaded.text
    doc_id = uploaded.json()["doc_id"]
    original = db.session.all

    def view_contract(sql, *params):
        if "FROM v_chatbot_policy" in sql:
            # PostgreSQL view/vector ranking are external boundaries, not SQLite features.
            return original(
                "SELECT c.doc_id,c.chunk_no,d.title,d.version,c.content FROM policy_chunk c "
                "JOIN policy_document d USING(doc_id) WHERE d.is_active=TRUE ORDER BY chunk_no"
            )
        return original(sql, *params)

    monkeypatch.setattr(db.session, "all", view_contract)
    session_id = client.post("/chat/sessions", headers=tokens[10]).json()["session_id"]
    path = f"/chat/sessions/{session_id}/messages"
    assert client.get(path, headers=tokens[40]).status_code == 404
    assert client.post(path, headers=tokens[40], json={"message": "Özel sohbet"}).status_code == 404
    response = client.post(path, headers=tokens[10], json={"message": "İzin hakkı kaç gün?"})
    assert response.status_code == 200, response.text
    assert response.json()["sources"][0]["doc_id"] == doc_id
    history = client.get(path, headers=tokens[10]).json()
    assert [row["sender"] for row in history] == ["USER", "ASSISTANT"]
    assert history[1]["sources"] == [{"doc_id": doc_id, "chunk_no": 1, "title": "Demo İzin", "version": "1.0"}]
    assert "hr" in db.pools_used and "chatbot" in db.pools_used


def test_policy_chunk_failure_rolls_back_document_and_earlier_chunks(system, monkeypatch):
    client, db, tokens, _ = system
    enable_policy_upload(db)
    client.app.state.ai.embed = Mock(side_effect=lambda texts: [[0.1] * 768 for _ in texts])
    original = db.session.execute

    def fail_second_chunk(sql, *params):
        if "INSERT INTO policy_chunk" in sql and params[1] == 2:
            raise HTTPException(503, "Simulated write failure")
        return original(sql, *params)

    monkeypatch.setattr(db.session, "execute", fail_second_chunk)
    response = client.post(
        "/policies",
        headers=tokens[10],
        data={"title": "Test", "version": "1.0", "category": "HR", "effective_date": "2026-01-01"},
        files={"file": ("policy.txt", b"A" * 2500, "text/plain")},
    )
    assert response.status_code == 503
    with db.transaction() as tx:
        assert tx.one("SELECT COUNT(*) AS n FROM policy_document")["n"] == 0
        assert tx.one("SELECT COUNT(*) AS n FROM policy_chunk")["n"] == 0


def test_out_of_scope_chat_is_stored_without_model_or_policy_access(system):
    client, db, tokens, _ = system
    provider = client.app.state.ai
    provider.embed, provider.generate = Mock(), Mock()
    session_id = client.post("/chat/sessions", headers=tokens[10]).json()["session_id"]
    path = f"/chat/sessions/{session_id}/messages"
    response = client.post(path, headers=tokens[10], json={"message": "Merhaba"})
    assert response.status_code == 200, response.text
    assert response.json()["intent"] == "OTHER"
    assert response.json()["sources"] == []
    history = client.get(path, headers=tokens[10]).json()
    assert [row["sender"] for row in history] == ["USER", "ASSISTANT"]
    assert history[1]["intent"] == "OTHER"
    provider.embed.assert_not_called()
    provider.generate.assert_not_called()


def test_login_throttle_blocks_before_database_and_ignores_forwarded_header(system):
    client, db, _, settings = system
    settings.login_max_attempts = 2
    app = create_app(settings, db)
    limited = TestClient(app)
    for name in ("unknown", "user10"):
        assert limited.post("/auth/token", data={"username": name, "password": "wrong"}).status_code == 401
    transactions = len(db.pools_used)
    result = limited.post(
        "/auth/token", data={"username": "user10", "password": "test-password-123"},
        headers={"X-Forwarded-For": "203.0.113.1"},
    )
    assert result.status_code == 429
    assert int(result.headers["Retry-After"]) > 0
    assert len(db.pools_used) == transactions


def approved_leave(db, start, owner=10):
    with db.transaction() as tx:
        tx.execute("INSERT INTO leave_type(leave_type_id,name,annual_quota,is_paid) VALUES(1,'Annual',14,TRUE) "
                   "ON CONFLICT(leave_type_id) DO NOTHING")
        key = tx.one("INSERT INTO request(requester_id,request_type,title,status) "
                     "VALUES(?,'LEAVE','Leave correction','APPROVED') RETURNING request_id", owner)["request_id"]
        tx.execute("INSERT INTO leave_request(request_id,leave_type_id,start_date,end_date,day_count,balance_applied) "
                   "VALUES(?,1,?,?,1,TRUE)", key, start, start)
        return key


@pytest.mark.parametrize("days,status", [(-1, 409), (0, 409), (1, 200)])
def test_employee_cancels_approved_leave_only_before_start(system, monkeypatch, days, status):
    client, db, tokens, _ = system
    effect = Mock(return_value="CANCELLED")
    monkeypatch.setattr("workdesk.workflow.source_effect", effect)
    key = approved_leave(db, date.today() + timedelta(days=days))
    response = client.post(f"/requests/{key}/cancel", headers=tokens[10])
    assert response.status_code == status, response.text
    with db.transaction() as tx:
        assert tx.one("SELECT status FROM request WHERE request_id=?", key)["status"] == (
            "CANCELLED" if days > 0 else "APPROVED"
        )
        if days <= 0:
            assert tx.one("SELECT COUNT(*) AS n FROM audit_log")["n"] == 0
    assert effect.call_count == (days > 0)


def test_hr_leave_correction_requires_reason_current_role_and_records_actual_actor(system, monkeypatch):
    client, db, tokens, _ = system
    with db.transaction() as tx:
        tx.execute("INSERT INTO app_role(role_id,code) VALUES(4,'HR')")
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(40,4)")
    key = approved_leave(db, date.today())
    path = f"/manage/leave-requests/{key}/cancel"
    data = {"reason": "İzin kullanılmadı; İK doğruladı."}
    assert client.post(path, headers=tokens[10], json=data).status_code == 403
    assert client.post(path, headers=tokens[40], json={"reason": " "}).status_code == 422
    with db.transaction() as tx:
        tx.execute("DELETE FROM employee_role WHERE employee_id=40 AND role_id=4")
    assert client.post(path, headers=tokens[40], json=data).status_code == 403
    with db.transaction() as tx:
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(40,4)")
    effect = Mock(side_effect=HTTPException(503, "DB unavailable"))
    monkeypatch.setattr("workdesk.workflow.source_effect", effect)
    assert client.post(path, headers=tokens[40], json=data).status_code == 503
    with db.transaction() as tx:
        assert tx.one("SELECT status FROM request WHERE request_id=?", key)["status"] == "APPROVED"
        assert tx.one("SELECT COUNT(*) AS n FROM audit_log")["n"] == 0
    effect.side_effect = None
    effect.return_value = "CANCELLED"
    response = client.post(path, headers=tokens[40], json=data)
    assert response.status_code == 200, response.text
    assert effect.call_args.args[2].employee_id == 40
    assert effect.call_args.kwargs["cancel"] is True
    with db.transaction() as tx:
        row = tx.one("SELECT actor_id,new_value FROM audit_log WHERE entity_name='leave_request'")
        assert row["actor_id"] == 40 and data["reason"] in row["new_value"]
        assert tx.one("SELECT recipient_id FROM notification WHERE request_id=?", key)["recipient_id"] == 10
    assert client.post(path, headers=tokens[40], json=data).status_code == 409
    own = approved_leave(db, date.today(), owner=40)
    assert client.post(f"/manage/leave-requests/{own}/cancel", headers=tokens[40], json=data).status_code == 403
    assert client.post(f"/requests/{own}/cancel", headers=tokens[40]).status_code == 409
    expense = draft(client, tokens[10])
    assert client.post(f"/manage/leave-requests/{expense}/cancel", headers=tokens[40], json=data).status_code == 409


def enable_admin(db, employee_id=40):
    with db.transaction() as tx:
        tx.execute("INSERT INTO app_role(role_id,code) VALUES(7,'ADMIN')")
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(?,7)", employee_id)


@pytest.mark.parametrize("kind,fields,status", RESOURCE_PAYLOADS[1:])
def test_admin_manages_assets_and_approves_assigned_resource_step(system, monkeypatch, kind, fields, status):
    client, db, tokens, _ = system
    enable_admin(db)
    catalog = (
        ("software_product", {"vendor": "Test", "name": "IDE", "monthly_cost": "100.00"})
        if kind == "SOFTWARE"
        else ("vehicle", {"plate": "TEST-1", "seats": 5})
    )
    response = client.post(f"/manage/{catalog[0]}", headers=tokens[40], json=catalog[1])
    assert response.status_code == 200, response.text
    assert "assets" in db.pools_used
    for step, approver in ((1, "PROJECT_LEAD"), (2, "ADMIN")):
        rule = client.post(
            "/manage/approval_rule",
            headers=tokens[40],
            json={"request_type": kind, "step_no": step, "approver_kind": approver},
        )
        assert rule.status_code == 200, rule.text
    obsolete = client.post(
        "/manage/approval_rule",
        headers=tokens[40],
        json={"request_type": kind, "step_no": 3, "approver_kind": "IT"},
    )
    assert obsolete.status_code == 422
    created = client.post(
        "/requests", headers=tokens[10], json={"request_type": kind, "title": "Asset", **fields}
    )
    key = created.json()["request_id"]
    assert client.post(f"/requests/{key}/submit", headers=tokens[10]).status_code == 200
    # ADMIN cannot override the personal first step.
    assert (
        client.post(
            f"/requests/{key}/decision", headers=tokens[40], json={"decision": "APPROVED"}
        ).status_code
        == 403
    )
    assert (
        client.post(f"/requests/{key}/decision", headers=tokens[20], json={"decision": "APPROVED"}).json()[
            "status"
        ]
        == "PENDING"
    )
    assert client.get("/approvals", headers=tokens[40]).json()["items"][0]["request_id"] == key
    original = db.session.one
    calls = []

    def effect(sql, *params):
        if "public.workdesk_apply_request_effect" in sql:
            calls.append(params)
            return {"status": status}
        return original(sql, *params)

    monkeypatch.setattr(db.session, "one", effect)
    decision = {"decision": "APPROVED"}
    if kind == "VEHICLE":
        decision["vehicle_id"] = 1
    approved = client.post(f"/requests/{key}/decision", headers=tokens[40], json=decision)
    assert approved.json()["status"] == status, approved.text
    assert calls == [(key, 40, decision.get("vehicle_id"), False)]
    assert (
        client.post(f"/requests/{key}/payment", headers=tokens[40], json={"bank_ref": "NO"}).status_code
        == 403
    )


@pytest.mark.parametrize("days", [14.5, "14.5", -1, 32768, True])
def test_entitlement_rejects_non_integer_or_out_of_range_days(system, days):
    client, db, tokens, _ = system
    enable_policy_upload(db)
    response = client.put(
        "/manage/leave-balances/10/1/2026", headers=tokens[10], json={"entitled_days": days}
    )
    assert response.status_code == 422


def test_integer_entitlement_and_five_day_advance_balance(system):
    client, db, tokens, _ = system
    enable_policy_upload(db)
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO leave_type(leave_type_id,name,annual_quota,is_paid) VALUES(1,'Annual',14,TRUE)"
        )
    response = client.put("/manage/leave-balances/10/1/2026", headers=tokens[10], json={"entitled_days": 14})
    assert response.status_code == 200, response.text
    assert response.json()["entitled_days"] == 14
    with db.transaction() as tx:
        tx.execute("UPDATE leave_balance SET used_days=19 WHERE employee_id=10")
    balance = client.get("/leave-balances", headers=tokens[10])
    assert balance.json()[0]["remaining_days"] == -5
    # Reducing entitlement below the existing five-day advance must roll back.
    response = client.put("/manage/leave-balances/10/1/2026", headers=tokens[10], json={"entitled_days": 13})
    assert response.status_code == 409
    assert client.get("/leave-balances", headers=tokens[10]).json()[0]["entitled_days"] == 14


def test_service_roles_cannot_read_other_employees_drafts_or_receipts(system):
    client, db, tokens, _ = system
    key = draft(client, tokens[10])
    item(client, tokens[10], key)
    file_id = receipt(client, tokens[10], key).json()["file_id"]
    # Finance (user 30) holds expense.pay but the draft is not payable yet: neither request nor receipt is visible.
    assert client.get(f"/requests/{key}", headers=tokens[30]).status_code == 404
    assert client.get(f"/receipts/{file_id}", headers=tokens[30]).status_code == 404
    assert client.get(f"/requests/{key}", headers=tokens[10]).status_code == 200
    assert client.post(f"/requests/{key}/submit", headers=tokens[10]).status_code == 200
    for who in (20, 30):
        assert (
            client.post(
                f"/requests/{key}/decision", headers=tokens[who], json={"decision": "APPROVED"}
            ).status_code
            == 200
        )
    # Once approved the payer may read it and download the receipt.
    assert client.get(f"/requests/{key}", headers=tokens[30]).status_code == 200
    assert client.get(f"/receipts/{file_id}", headers=tokens[30]).status_code == 200


def test_asset_manager_cannot_read_vehicle_or_software_drafts(system):
    client, db, tokens, _ = system
    with db.transaction() as tx:
        tx.execute("INSERT INTO app_role(role_id,code) VALUES(7,'ADMIN')")
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(40,7)")
    tokens[40] = {
        "Authorization": "Bearer "
        + client.post("/auth/token", data={"username": "user40", "password": "test-password-123"}).json()[
            "access_token"
        ]
    }
    with db.transaction() as tx:
        tx.execute("INSERT INTO software_product(product_id,vendor,name,monthly_cost) VALUES(1,'V','N',10)")
    response = client.post(
        "/requests",
        headers=tokens[10],
        json={
            "request_type": "SOFTWARE",
            "title": "IDE",
            "software": {"product_id": 1, "seat_count": 1, "duration_months": 12},
        },
    )
    key = response.json()["request_id"]
    assert client.get(f"/requests/{key}", headers=tokens[40]).status_code == 404


def test_draft_update_does_not_write_request_type(system):
    client, db, tokens, _ = system
    key = draft(client, tokens[10])
    statements = []
    original = db.session.execute
    db.session.execute = lambda sql, *params: (statements.append(sql), original(sql, *params))[1]
    try:
        response = client.put(
            f"/requests/{key}",
            headers=tokens[10],
            json={"request_type": "EXPENSE", "title": "Renamed", "expense": {"business_purpose": "x"}},
        )
    finally:
        db.session.execute = original
    assert response.status_code == 200, response.text
    updates = [sql for sql in statements if sql.startswith("UPDATE request SET")]
    assert updates and all("request_type" not in sql for sql in updates)
    with db.transaction() as tx:
        assert tx.one("SELECT title FROM request WHERE request_id=?", key)["title"] == "Renamed"


def test_hr_account_upsert_binds_values_instead_of_reading_excluded(system):
    client, db, tokens, _ = system
    with db.transaction() as tx:
        tx.execute("INSERT INTO app_role(role_id,code) VALUES(4,'HR')")
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(40,4)")
    hr = {
        "Authorization": "Bearer "
        + client.post("/auth/token", data={"username": "user40", "password": "test-password-123"}).json()[
            "access_token"
        ]
    }
    statements = []
    original = db.session.execute
    db.session.execute = lambda sql, *params: (statements.append(sql), original(sql, *params))[1]
    try:
        for password in (
            "first-new-password-1",
            "second-new-password-2",
        ):  # create, then reset (conflict path)
            response = client.put(
                "/manage/employees/10/account", headers=hr, json={"username": "user10", "password": password}
            )
            assert response.status_code == 200, response.text
    finally:
        db.session.execute = original
    upserts = [sql for sql in statements if "INSERT INTO user_account" in sql]
    assert upserts and all("excluded" not in sql for sql in upserts)
    login = client.post("/auth/token", data={"username": "user10", "password": "second-new-password-2"})
    assert login.status_code == 200


class FakeDatabaseError(Exception):
    __module__ = "pyodbc"


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (
            ("P0001", "[P0001] ERROR:  bakımdaki araç atanamaz;\nError while executing the query (1)"),
            "bakımdaki araç atanamaz",
        ),
        (
            ("23514", "ERROR:  kalan bakiye -5 günün altına inemez (hak=14, kullanılan=19, talep=1)"),
            "kalan bakiye -5 günün altına inemez (hak=14, kullanılan=19, talep=1)",
        ),
        # Table-level violations and UNIQUE conflicts keep the generic message (no relation/constraint/hash leak).
        (
            ("23514", 'ERROR:  new row for relation "leave_balance" violates check constraint "x"'),
            "İşlem veri kısıtıyla çakıştı; değişiklikler geri alındı.",
        ),
        (
            ("23505", 'ERROR:  duplicate key value violates unique constraint "uq_receipt_sha256_active"\nDETAIL: abc'),
            "Bu fiş dosyası daha önce yüklenmiş; aynı fiş iki kez kullanılamaz.",
        ),
        (
            ("23505", 'ERROR:  duplicate key value violates unique constraint "dish_name_key"'),
            "Bu adla bir yemek zaten var.",
        ),
    ],
)
def test_database_rule_messages_reach_the_user_without_leaking_internals(system, monkeypatch, args, expected):
    client, _, tokens, _ = system
    from workdesk import workflow

    def boom(*_):
        raise FakeDatabaseError(*args)

    monkeypatch.setattr(workflow, "submit", boom)
    # Default TestClient re-raises anything that escapes the app, which is what used to drop the connection.
    origin = "http://localhost:5173"
    response = client.post("/requests/1/submit", headers={**tokens[10], "Origin": origin})
    assert response.status_code == 409
    assert response.json()["detail"] == expected
    assert response.headers["access-control-allow-origin"] == origin


@pytest.mark.parametrize(("state", "status"), [("22021", 422), ("22003", 422), ("08S01", 503)])
def test_database_data_and_connection_errors_have_distinct_statuses(system, monkeypatch, state, status):
    client, _, tokens, _ = system
    from workdesk import workflow

    def boom(*_):
        raise FakeDatabaseError(state, "ERROR:  secret detail")

    monkeypatch.setattr(workflow, "submit", boom)
    response = client.post("/requests/1/submit", headers=tokens[10])
    assert response.status_code == status
    assert "secret" not in response.text


def leave_request_body(start, days=2):
    return {
        "request_type": "LEAVE",
        "title": "Leave",
        "leave": {
            "leave_type_id": 1,
            "start_date": str(start),
            "end_date": str(start + timedelta(days=days - 1)),
            "day_count": days,
        },
    }


def test_leave_submit_requires_balance_row_and_rejects_overlap(system):
    client, db, tokens, _ = system
    start = date(date.today().year + 1, 3, 10)
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO leave_type(leave_type_id,name,annual_quota,is_paid) VALUES(1,'Annual',14,TRUE)"
        )
        tx.execute("INSERT INTO approval_rule(request_type,step_no,approver_kind) VALUES('LEAVE',1,'PROJECT_LEAD')")

    def create(first_day):
        response = client.post("/requests", headers=tokens[10], json=leave_request_body(first_day))
        return client.post(f"/requests/{response.json()['request_id']}/submit", headers=tokens[10])

    missing = create(start)
    assert missing.status_code == 409 and "bakiyeniz tanımlı değil" in missing.json()["detail"]
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO leave_balance(employee_id,leave_type_id,year,entitled_days) VALUES(10,1,?,14)",
            start.year,
        )
    assert create(start).status_code == 200
    overlapping = create(start + timedelta(days=1))
    assert overlapping.status_code == 409 and "çakışıyor" in overlapping.json()["detail"]
    assert create(start + timedelta(days=2)).status_code == 200


def test_past_vehicle_and_future_expense_are_rejected(system):
    client, db, tokens, _ = system
    past = date.today() - timedelta(days=3)
    request = client.post(
        "/requests",
        headers=tokens[10],
        json={
            "request_type": "VEHICLE",
            "title": "Old trip",
            "vehicle": {
                "start_at": f"{past}T09:00:00+03:00",
                "end_at": f"{past}T11:00:00+03:00",
                "destination": "Office",
            },
        },
    )
    response = client.post(f"/requests/{request.json()['request_id']}/submit", headers=tokens[10])
    assert response.status_code == 409 and "Geçmiş" in response.json()["detail"]
    draft = client.post(
        "/requests",
        headers=tokens[10],
        json={"request_type": "EXPENSE", "title": "Trip", "expense": {"business_purpose": "Visit"}},
    ).json()["request_id"]
    response = client.put(
        f"/requests/{draft}/items/1",
        headers=tokens[10],
        json={
            "category_id": 1,
            "spent_on": str(date.today() + timedelta(days=2)),
            "merchant": "Cafe",
            "amount": "10.00",
        },
    )
    assert response.status_code == 422


def test_hr_cannot_take_over_privileged_account_and_admin_cannot_lock_itself_out(system):
    client, db, tokens, _ = system
    enable_admin(db)  # employee 40 = ADMIN; employee 30 = FINANCE in the fixture
    with db.transaction() as tx:
        tx.execute("INSERT INTO app_role(role_id,code) VALUES(4,'HR')")
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(10,4)")
    body = {"username": "taken", "password": "brand-new-password"}
    for target in (40, 30):
        assert client.put(f"/manage/employees/{target}/account", headers=tokens[10], json=body).status_code == 403
    assert client.put("/manage/employees/20/account", headers=tokens[10], json=body).status_code == 200
    assert client.delete("/manage/employees/40/roles/7", headers=tokens[40]).status_code == 409
    assert client.get("/me", headers=tokens[40]).json()["roles"] == ["ADMIN"]


@pytest.mark.parametrize(
    "path", ["/requests/99999999999999999999", "/requests?offset=99999999999999999999", "/menus?start=9999-12-31"]
)
def test_out_of_range_values_are_client_errors(system, path):
    client, _, tokens, _ = system
    assert client.get(path, headers=tokens[10]).status_code == 422


def test_nul_character_is_rejected_instead_of_truncated(system):
    client, _, tokens, _ = system
    body = {"request_type": "EXPENSE", "title": "a\x00b", "expense": {"business_purpose": "Visit"}}
    assert client.post("/requests", headers=tokens[10], json=body).status_code == 422


def test_detail_and_inbox_show_who_asked_and_who_decides(system):
    client, _, tokens, _ = system
    key = client.post(
        "/requests",
        headers=tokens[10],
        json={"request_type": "EXPENSE", "title": "Trip", "expense": {"business_purpose": "Visit"}},
    ).json()["request_id"]
    client.put(
        f"/requests/{key}/items/1",
        headers=tokens[10],
        json={"category_id": 1, "spent_on": date.today().isoformat(), "merchant": "Cafe", "amount": "10.00"},
    )
    client.put(
        f"/requests/{key}/items/1/receipt",
        headers=tokens[10],
        files={"file": ("a.png", image_bytes(), "image/png")},
    )
    assert client.post(f"/requests/{key}/submit", headers=tokens[10]).status_code == 200
    inbox = client.get("/approvals", headers=tokens[20]).json()["items"]
    assert inbox[0]["requester_name"] == "User10 Test"
    detail = client.get(f"/requests/{key}", headers=tokens[20]).json()
    assert detail["requester_name"] == "User10 Test"
    assert detail["steps"][0]["approver_name"] == "User20 Test"
    assert detail["steps"][1]["approver_role"] == "FINANCE"


def test_missing_notification_and_expense_item_are_not_found(system):
    client, _, tokens, _ = system
    assert client.put("/notifications/999/read", headers=tokens[10]).status_code == 404
    key = client.post(
        "/requests",
        headers=tokens[10],
        json={"request_type": "EXPENSE", "title": "Trip", "expense": {"business_purpose": "Visit"}},
    ).json()["request_id"]
    assert client.delete(f"/requests/{key}/items/55", headers=tokens[10]).status_code == 404


def test_policy_questions_beyond_the_model_limit_get_a_busy_answer_without_blocking(system):
    client, _, tokens, settings = system
    provider = client.app.state.ai
    provider.embed, provider.generate = Mock(), Mock()
    for _ in range(settings.ai_concurrency):
        assert provider.slots.acquire(blocking=False)
    session_id = client.post("/chat/sessions", headers=tokens[10]).json()["session_id"]
    response = client.post(
        f"/chat/sessions/{session_id}/messages", headers=tokens[10], json={"message": "İzin hakkı kaç gün?"}
    )
    assert response.status_code == 200 and "yoğun" in response.json()["content"]
    provider.embed.assert_not_called()
    provider.generate.assert_not_called()


@pytest.mark.parametrize("decision", ["APPROVED", "REJECTED", "REVISE"])
def test_decision_comment_limits_and_revision_notification(system, decision):
    client, db, tokens, _ = system
    key = client.post(
        "/requests",
        headers=tokens[10],
        json={"request_type": "EXPENSE", "title": "Trip", "expense": {"business_purpose": "Visit"}},
    ).json()["request_id"]
    client.put(
        f"/requests/{key}/items/1",
        headers=tokens[10],
        json={"category_id": 1, "spent_on": date.today().isoformat(), "merchant": "Cafe", "amount": "10.00"},
    )
    client.put(
        f"/requests/{key}/items/1/receipt",
        headers=tokens[10],
        files={"file": ("a.png", image_bytes(), "image/png")},
    )
    assert client.post(f"/requests/{key}/submit", headers=tokens[10]).status_code == 200
    path = f"/requests/{key}/decision"
    limit = 480 if decision == "REVISE" else 500
    if decision == "REVISE":
        assert client.post(path, headers=tokens[20], json={"decision": decision}).status_code == 422
    assert client.post(
        path, headers=tokens[20], json={"decision": decision, "comment": "a" * (limit + 1)}
    ).status_code == 422
    comment = "a" * limit
    response = client.post(path, headers=tokens[20], json={"decision": decision, "comment": comment})
    assert response.status_code == 200, response.text
    assert response.json()["status"] == ("PENDING" if decision == "APPROVED" else "REJECTED")
    detail = client.get(f"/requests/{key}", headers=tokens[10]).json()
    assert detail["steps"][0]["comment"] == (f"Düzeltme istendi: {comment}" if decision == "REVISE" else comment)
    if decision == "REVISE":
        message = client.get("/notifications", headers=tokens[10]).json()[0]["message"]
        assert len(message) <= 255 and message.endswith("yeniden başvurabilirsiniz.")


def test_delegation_can_be_ended_and_past_delegations_are_rejected(system):
    client, db, tokens, _ = system
    with db.transaction() as tx:
        tx.execute("INSERT INTO app_role(role_id,code) VALUES(2,'PROJECT_LEAD')")
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(20,2)")
    today = date.today()
    past = {"delegate_id": 40, "start_date": str(today - timedelta(days=9)), "end_date": str(today - timedelta(days=1))}
    assert client.post("/delegations", headers=tokens[20], json=past).status_code == 422
    current = {"delegate_id": 40, "start_date": str(today), "end_date": str(today + timedelta(days=3))}
    key = client.post("/delegations", headers=tokens[20], json=current).json()["delegation_id"]
    assert client.delete(f"/delegations/{key}", headers=tokens[40]).status_code == 404  # only the owner
    response = client.delete(f"/delegations/{key}", headers=tokens[20])
    assert response.status_code == 200 and response.json()["result"] == "deleted"
    assert client.get("/delegations", headers=tokens[20]).json() == []


def test_ending_a_used_delegation_preserves_the_decision_date(system):
    client, db, tokens, _ = system
    with db.transaction() as tx:
        tx.execute("INSERT INTO app_role(role_id,code) VALUES(2,'PROJECT_LEAD')")
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(20,2)")
    today = date.today()
    end = today + timedelta(days=3)
    delegation = client.post(
        "/delegations",
        headers=tokens[20],
        json={"delegate_id": 40, "start_date": str(today - timedelta(days=2)), "end_date": str(end)},
    )
    assert delegation.status_code == 200, delegation.text
    delegation_id = delegation.json()["delegation_id"]
    request_id = draft(client, tokens[10])
    item(client, tokens[10], request_id)
    assert receipt(client, tokens[10], request_id).status_code == 200
    assert client.post(f"/requests/{request_id}/submit", headers=tokens[10]).status_code == 200
    decision = client.post(
        f"/requests/{request_id}/decision", headers=tokens[40], json={"decision": "REJECTED"}
    )
    assert decision.status_code == 200, decision.text
    path = f"/delegations/{delegation_id}"
    with db.transaction() as tx:
        assert tx.one("SELECT delegation_id FROM approval_step WHERE request_id=? AND step_no=1", request_id) == {
            "delegation_id": delegation_id
        }
        # SQLite's now() is UTC, but the authorization window uses the database's local date.
        tx.execute("UPDATE approval_step SET decided_at=? WHERE request_id=? AND step_no=1", today, request_id)
    assert client.delete(path, headers=tokens[20]).status_code == 409
    assert client.get("/delegations", headers=tokens[20]).json()[0]["end_date"] == str(end)

    yesterday = today - timedelta(days=1)
    with db.transaction() as tx:
        tx.execute("UPDATE approval_step SET decided_at=? WHERE request_id=? AND step_no=1", yesterday, request_id)
    response = client.delete(path, headers=tokens[20])
    assert response.status_code == 200 and response.json()["result"] == "ended", response.text
    assert client.get("/delegations", headers=tokens[20]).json()[0]["end_date"] == str(yesterday)


def test_pending_approver_hears_about_cancellation(system):
    client, _, tokens, _ = system
    key = client.post(
        "/requests",
        headers=tokens[10],
        json={"request_type": "EXPENSE", "title": "Trip", "expense": {"business_purpose": "Visit"}},
    ).json()["request_id"]
    client.put(
        f"/requests/{key}/items/1",
        headers=tokens[10],
        json={"category_id": 1, "spent_on": date.today().isoformat(), "merchant": "Cafe", "amount": "10.00"},
    )
    client.put(
        f"/requests/{key}/items/1/receipt",
        headers=tokens[10],
        files={"file": ("a.png", image_bytes(), "image/png")},
    )
    assert client.post(f"/requests/{key}/submit", headers=tokens[10]).status_code == 200
    assert client.post(f"/requests/{key}/cancel", headers=tokens[10]).status_code == 200
    messages = [n["message"] for n in client.get("/notifications", headers=tokens[20]).json()]
    assert messages[0] == "Onayınızla ilgili bir talep iptal edildi."


def test_detail_shows_totals_limits_and_requester_balance_only_to_the_decider(system):
    client, db, tokens, _ = system
    with db.transaction() as tx:
        tx.execute("UPDATE expense_category SET max_per_item=50 WHERE category_id=1")
        tx.execute(
            "INSERT INTO leave_type(leave_type_id,name,annual_quota,is_paid) VALUES(1,'Annual',14,TRUE)"
        )
        tx.execute("INSERT INTO approval_rule(request_type,step_no,approver_kind) VALUES('LEAVE',1,'PROJECT_LEAD')")
        tx.execute(
            "INSERT INTO leave_balance(employee_id,leave_type_id,year,entitled_days,used_days) VALUES(10,1,?,14,9)",
            date.today().year + 1,
        )
    expense_id = client.post(
        "/requests",
        headers=tokens[10],
        json={"request_type": "EXPENSE", "title": "Trip", "expense": {"business_purpose": "Visit"}},
    ).json()["request_id"]
    client.put(
        f"/requests/{expense_id}/items/1",
        headers=tokens[10],
        json={"category_id": 1, "spent_on": date.today().isoformat(), "merchant": "Cafe", "amount": "80.00"},
    )
    context = client.get(f"/requests/{expense_id}", headers=tokens[10]).json()["context"]
    assert context["items"]["1"]["over_limit"] is True and float(context["total_try"]) == 80
    leave_id = client.post(
        "/requests", headers=tokens[10], json=leave_request_body(date(date.today().year + 1, 3, 10))
    ).json()["request_id"]
    assert client.post(f"/requests/{leave_id}/submit", headers=tokens[10]).status_code == 200
    context = client.get(f"/requests/{leave_id}", headers=tokens[20]).json()["context"]
    assert (context["remaining_days"], context["remaining_after"]) == (5, 3)


@pytest.mark.parametrize(
    ("path", "view"),
    [("/reports/approval-duration", "v_department_approval_duration"), ("/reports/license-cost", "v_project_license_cost")],
)
def test_new_reports_use_reporting_pool_and_department_scope(system, monkeypatch, path, view):
    client, db, tokens, _ = system
    assert client.get(path, headers=tokens[10]).status_code == 403
    with db.transaction() as tx:
        tx.execute("INSERT INTO app_role(role_id,code) VALUES(3,'DEPT_HEAD')")
        tx.execute("INSERT INTO employee_role(employee_id,role_id) VALUES(20,3)")
        tx.execute("UPDATE department SET head_employee_id=20 WHERE dept_id=1")
    seen, original = [], db.session.all

    def view_contract(sql, *params):
        if view in sql:
            seen.append((sql, params))
            return []
        return original(sql, *params)

    monkeypatch.setattr(db.session, "all", view_contract)
    assert client.get(path, headers=tokens[20]).status_code == 200
    assert "WHERE dept_id IN (?)" in seen[0][0] and seen[0][1][0] == 1
    assert client.get(path + "?dept_id=99", headers=tokens[20]).json() == [] and len(seen) == 1
    assert "reporting" in db.pools_used
