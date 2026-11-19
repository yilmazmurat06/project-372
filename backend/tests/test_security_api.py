from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from workdesk.config import Settings
from workdesk.main import create_app
from workdesk.models import RequestInput
from workdesk.security import User, current_user, hash_password, issue_token, verify_password


class IdentitySession:
    def __init__(self):
        self.roles = {"FINANCE"}
        self.active = True

    def one(self, sql, *params):
        if "JOIN department" in sql:
            return {
                "employee_id": params[0],
                "dept_id": 2,
                "first_name": "Ada",
                "last_name": "Yılmaz",
                "department_name": "Engineering",
            }
        if "JOIN user_account" in sql:
            return {"employee_id": params[0], "dept_id": 2} if self.active else None
        raise AssertionError(sql)

    def all(self, sql, *params):
        assert "employee_role" in sql
        return [{"code": r} for r in self.roles]


class FakeDatabase:
    def __init__(self, session=None):
        self.session = session or IdentitySession()

    @contextmanager
    def transaction(self, pool="app"):
        yield self.session

    def close(self):
        pass


@pytest.fixture
def setup(tmp_path):
    settings = Settings(jwt_secret="x" * 48, storage_dir=tmp_path, _env_file=None)
    db = FakeDatabase()
    app = create_app(settings, db)
    with TestClient(app) as client:
        yield client, app, db, settings


def test_health_openapi_and_auth_required(setup):
    client, _, _, _ = setup
    assert client.get("/health/live").json() == {"status": "ok"}
    schema = client.get("/openapi.json").json()
    assert len(schema["paths"]) >= 60
    assert client.get("/requests").status_code == 401
    assert "password_hash" not in schema["components"]["schemas"]


def test_current_roles_are_loaded_for_old_token(setup):
    client, _, db, settings = setup
    headers = {"Authorization": "Bearer " + issue_token(settings, 10)}
    assert client.get("/me", headers=headers).json()["roles"] == ["FINANCE"]
    db.session.roles.clear()
    assert client.get("/me", headers=headers).json()["roles"] == []
    response = client.post("/requests/1/payment", json={"bank_ref": "REF"}, headers=headers)
    assert response.status_code == 403
    db.session.active = False
    assert client.get("/me", headers=headers).status_code == 401


@pytest.mark.parametrize("mutation", ["expired", "issuer", "audience", "algorithm", "missing_exp"])
def test_jwt_claims_enforced(setup, mutation):
    client, _, _, settings = setup
    now = datetime.now(timezone.utc)
    claims = {
        "sub": "10",
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    algorithm = "HS256"
    if mutation == "expired":
        claims["exp"] = now - timedelta(minutes=5)
    elif mutation == "issuer":
        claims["iss"] = "other"
    elif mutation == "audience":
        claims["aud"] = "other"
    elif mutation == "algorithm":
        algorithm = "HS384"
    else:
        del claims["exp"]
    token = jwt.encode(claims, settings.secret(), algorithm=algorithm)
    assert client.get("/me", headers={"Authorization": "Bearer " + token}).status_code == 401


@pytest.mark.parametrize(
    "roles,path,method,body",
    [
        ({"HR"}, "/manage/employees/2/roles/1", "put", None),
        ({"ADMIN"}, "/requests/1/payment", "post", {"bank_ref": "REF"}),
        ({"EMPLOYEE"}, "/manage/employee", "get", None),
        ({"IT"}, "/reports/department-spend", "get", None),
    ],
)
def test_permissions_do_not_bleed(setup, roles, path, method, body):
    client, app, _, _ = setup
    app.dependency_overrides[current_user] = lambda: User(10, frozenset(roles), 2)
    assert client.request(method, path, json=body).status_code == 403


def test_payload_cannot_choose_identity_or_status(setup):
    client, app, _, _ = setup
    app.dependency_overrides[current_user] = lambda: User(10, frozenset(), 2)
    payload = {
        "request_type": "SOFTWARE",
        "title": "IDE",
        "software": {"product_id": 1, "seat_count": 1, "duration_months": 12},
        "requester_id": 99,
        "status": "APPROVED",
    }
    assert client.post("/requests", json=payload).status_code == 422


def test_type_and_dates_are_validated():
    with pytest.raises(ValidationError):
        RequestInput(
            request_type="LEAVE", title="x", software={"product_id": 1, "seat_count": 1, "duration_months": 1}
        )
    with pytest.raises(ValidationError):
        RequestInput(
            request_type="LEAVE",
            title="x",
            leave={"leave_type_id": 1, "start_date": "2026-12-31", "end_date": "2026-01-01", "day_count": 1},
        )


def test_password_roundtrip():
    hashed = hash_password("strong-password-123")
    assert verify_password("strong-password-123", hashed)
    assert not verify_password("wrong", hashed)
    assert not verify_password("x", "invalid")
    with pytest.raises(HTTPException):
        hash_password("short")


def test_active_user_has_base_permissions_without_employee_role():
    user = User(10, frozenset(), 2)
    assert user.can("request.create")
    assert not user.can("anything.unknown")


def test_current_seven_roles_and_admin_asset_permissions():
    from workdesk.security import PERMISSIONS

    assert set(PERMISSIONS) == {
        "EMPLOYEE",
        "PROJECT_LEAD",
        "DEPT_HEAD",
        "HR",
        "FINANCE",
        "CAFETERIA",
        "ADMIN",
    }
    assert User(10, frozenset({"ADMIN"}), 2).can("asset.manage")
    assert not User(10, frozenset({"ADMIN"}), 2).can("expense.pay")
    assert not User(10, frozenset({"IT"}), 2).can("asset.manage")
