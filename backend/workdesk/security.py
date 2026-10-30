from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer

oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/token")
BASE = {
    "request.create",
    "request.read",
    "request.edit",
    "approval.decide",
    "menu.read",
    "meal.rate",
    "chat.use",
    "leave.read",
    "catalog.read",
    "notification.read",
}
PERMISSIONS = {
    "EMPLOYEE": set(),
    "PROJECT_LEAD": {"delegation.manage"},
    "DEPT_HEAD": {"delegation.manage", "report.department"},
    "HR": {"employee.manage", "leave.manage", "policy.upload", "delegation.manage"},
    "FINANCE": {"expense.pay", "report.finance", "delegation.manage"},
    "IT": {"asset.manage", "delegation.manage"},
    "CAFETERIA": {"cafeteria.manage"},
    "ADMIN": {
        "organization.manage",
        "role.assign",
        "config.manage",
        "policy.upload",
        "report.all",
        "delegation.manage",
    },
}


@dataclass(frozen=True)
class User:
    employee_id: int
    roles: frozenset[str]
    dept_id: int

    def can(self, permission):
        return permission in BASE or any(permission in PERMISSIONS.get(r, ()) for r in self.roles)


def require(user, permission):
    if not user.can(permission):
        raise HTTPException(403, "Bu işlem için yetkiniz yok.")


def load_user(tx, employee_id):
    row = tx.one(
        "SELECT e.employee_id, e.dept_id FROM employee e "
        "JOIN user_account u ON u.employee_id=e.employee_id "
        "WHERE e.employee_id=? AND e.is_active=TRUE",
        employee_id,
    )
    if not row:
        raise HTTPException(401, "Hesap bulunamadı veya pasif.", headers={"WWW-Authenticate": "Bearer"})
    roles = tx.all(
        "SELECT r.code FROM employee_role er JOIN app_role r USING(role_id) WHERE er.employee_id=?",
        employee_id,
    )
    return User(employee_id, frozenset(r["code"] for r in roles), row["dept_id"])


def current_user(request: Request, token: str = Depends(oauth2)):
    settings = request.app.state.settings
    try:
        claims = jwt.decode(
            token,
            settings.secret(),
            algorithms=["HS256"],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": ["sub", "exp", "iat", "iss", "aud"]},
        )
        employee_id = int(claims["sub"])
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(
            401, "Geçersiz veya süresi dolmuş token.", headers={"WWW-Authenticate": "Bearer"}
        ) from None
    with request.app.state.db.transaction() as tx:
        return load_user(tx, employee_id)


def issue_token(settings, employee_id):
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(employee_id),
            "iat": now,
            "exp": now + timedelta(minutes=settings.token_minutes),
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
        },
        settings.secret(),
        algorithm="HS256",
    )


def hash_password(password):
    raw = password.encode()
    if not 12 <= len(raw) <= 72:
        raise HTTPException(422, "Parola UTF-8 olarak 12–72 bayt olmalı.")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode()


def verify_password(password, hashed):
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except (ValueError, TypeError):
        return False
