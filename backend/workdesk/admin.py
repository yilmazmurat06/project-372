"""Explicit management resources; no arbitrary SQL/table/column input."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field, model_validator

from .models import ID, Input, RequestType
from .repository import audit, insert, needed
from .security import User, current_user, hash_password, load_user, require

router = APIRouter(prefix="/manage", tags=["management"])


class Department(Input):
    name: str = Field(min_length=1, max_length=100)
    parent_dept_id: ID | None = None
    head_employee_id: ID | None = None


class JobTitle(Input):
    name: str = Field(min_length=1, max_length=100)
    level: int = Field(ge=1, le=10)


class Project(Input):
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=120)
    dept_id: ID
    lead_employee_id: ID
    start_date: date
    end_date: date | None = None
    status: Literal["ACTIVE", "ON_HOLD", "CLOSED"] = "ACTIVE"


class Employee(Input):
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    email: str = Field(min_length=3, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    phone: str | None = Field(default=None, max_length=20)
    hire_date: date
    dept_id: ID
    manager_id: ID | None = None
    job_title_id: ID
    employment_type: Literal["FULL_TIME", "PART_TIME", "INTERN", "CONTRACTOR"]
    is_active: bool = True

    @model_validator(mode="after")
    def hire_date_is_plausible(self):
        # İşe başlayacak çalışan en fazla bir yıl önceden kaydedilebilir; 2031 gibi yazım hataları veri kirletir (yük testi ajanı bulgusu).
        if self.hire_date > date.today() + timedelta(days=366):
            raise ValueError("İşe giriş tarihi en fazla bir yıl sonrası olabilir.")
        return self


class LeaveType(Input):
    name: str = Field(min_length=1, max_length=50)
    annual_quota: int = Field(ge=0, le=366)
    is_paid: bool


class Vehicle(Input):
    plate: str = Field(min_length=1, max_length=15)
    brand: str | None = Field(default=None, max_length=40)
    model: str | None = Field(default=None, max_length=40)
    seats: int = Field(gt=0, le=100)
    status: Literal["AVAILABLE", "MAINTENANCE", "RETIRED"] = "AVAILABLE"


class Product(Input):
    vendor: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    license_model: str | None = Field(default=None, max_length=20)
    monthly_cost: Decimal = Field(ge=0, max_digits=10, decimal_places=2)


class Cafeteria(Input):
    name: str = Field(min_length=1, max_length=80)
    location: str | None = Field(default=None, max_length=120)


class Dish(Input):
    name: str = Field(min_length=1, max_length=100)
    category: str | None = Field(default=None, max_length=30)
    calories: int | None = Field(default=None, ge=0, le=32767)
    is_vegetarian: bool = False


class Allergen(Input):
    name: str = Field(min_length=1, max_length=50)


class Menu(Input):
    cafeteria_id: ID
    menu_date: date
    meal_period: Literal["LUNCH", "DINNER"]

    @model_validator(mode="after")
    def date_is_plausible(self):
        if abs((self.menu_date - date.today()).days) > 366:
            raise ValueError("Menü tarihi bugünden en fazla bir yıl önce ya da sonra olabilir.")
        return self


class Rule(Input):
    request_type: RequestType
    step_no: int = Field(gt=0, le=32767)
    approver_kind: Literal["PROJECT_LEAD", "DEPT_HEAD", "HR", "FINANCE", "ADMIN"]
    min_amount: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class Category(Input):
    name: str = Field(min_length=1, max_length=50)
    max_per_item: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class Currency(Input):
    currency_code: str = Field(pattern=r"^[A-Z]{3}$")
    name: str = Field(min_length=1, max_length=50)
    symbol: str | None = Field(default=None, max_length=5)


class Rate(Input):
    rate_to_try: Decimal = Field(gt=0, max_digits=18, decimal_places=6)


class Entitlement(Input):
    entitled_days: int = Field(strict=True, ge=0, le=32767)


class Account(Input):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=12, max_length=72)


class Membership(Input):
    joined_at: date
    left_at: date | None = None
    role_in_project: str | None = Field(default=None, max_length=50)


# Resource, PK, payload, permission, pool. Every identifier is defined here, not by the caller.
RESOURCES = [
    ("department", "dept_id", Department, "organization.manage", "management"),
    ("job_title", "job_title_id", JobTitle, "organization.manage", "management"),
    ("project", "project_id", Project, "organization.manage", "management"),
    ("employee", "employee_id", Employee, "employee.manage", "hr"),
    ("leave_type", "leave_type_id", LeaveType, "leave.manage", "hr"),
    ("vehicle", "vehicle_id", Vehicle, "asset.manage", "assets"),
    ("software_product", "product_id", Product, "asset.manage", "assets"),
    ("cafeteria", "cafeteria_id", Cafeteria, "cafeteria.manage", "cafeteria"),
    ("dish", "dish_id", Dish, "cafeteria.manage", "cafeteria"),
    ("allergen", "allergen_id", Allergen, "cafeteria.manage", "cafeteria"),
    ("daily_menu", "menu_id", Menu, "cafeteria.manage", "cafeteria"),
    ("approval_rule", "rule_id", Rule, "config.manage", "management"),
    ("expense_category", "category_id", Category, "config.manage", "management"),
]


def register(table, pk, model, permission, pool):
    def listing(request: Request, user: User = Depends(current_user), limit: int = 100, offset: int = 0):
        require(user, permission)
        if not 1 <= limit <= 200 or offset < 0:
            raise HTTPException(422, "Geçersiz sayfalama.")
        with request.app.state.db.transaction(pool) as tx:
            return tx.all(f"SELECT * FROM {table} ORDER BY {pk} LIMIT ? OFFSET ?", limit, offset)

    def create(data: model, request: Request, user: User = Depends(current_user)):
        require(user, permission)
        with request.app.state.db.transaction(pool) as tx:
            user = load_user(tx, user.employee_id)
            require(user, permission)
            key = insert(tx, table, data.model_dump(), pk)
            audit(tx, user, table, key, "INSERT", new=data.model_dump())
            return {pk: key}

    def update(key: int, data: model, request: Request, user: User = Depends(current_user)):
        require(user, permission)
        with request.app.state.db.transaction(pool) as tx:
            user = load_user(tx, user.employee_id)
            require(user, permission)
            old = needed(tx.one(f"SELECT * FROM {table} WHERE {pk}=? FOR UPDATE", key))
            if table == "department" and (data.parent_dept_id == key):
                raise HTTPException(422, "Departman kendisine bağlanamaz.")
            if table == "employee" and key == user.employee_id and not data.is_active:
                # Tek İK/ADMIN hesabı kendini pasife alırsa kurtarma yalnızca başka bir yetkiliyle mümkün olur (yük testinde yaşandı).
                raise HTTPException(409, "Kendi hesabınızı pasife alamazsınız; başka bir yetkili yapmalıdır.")
            # Gönderilmeyen alanlar korunur: tam gövde zorunluluğu olmayan alanlarda kısmi PUT veriyi (ör. yemeğin kalorisi,
            # vejetaryen bilgisi) sessizce sıfırlıyordu (yemekhane ajanı bulgusu).
            values = data.model_dump(exclude_unset=True)
            if not values:
                raise HTTPException(422, "Güncellenecek en az bir alan gönderin.")
            tx.execute(
                f"UPDATE {table} SET " + ",".join(f"{column}=?" for column in values) + f" WHERE {pk}=?",
                *values.values(),
                key,
            )
            audit(tx, user, table, key, "UPDATE", old, values)
            return {pk: key}

    for path, endpoint, methods in [
        (f"/{table}", listing, ["GET"]),
        (f"/{table}", create, ["POST"]),
        (f"/{table}/{{key}}", update, ["PUT"]),
    ]:
        router.add_api_route(path, endpoint, methods=methods, name=f"{table}_{endpoint.__name__}")


for resource in RESOURCES:
    register(*resource)


@router.put("/employees/{employee_id}/account")
def account(employee_id: int, data: Account, request: Request, user: User = Depends(current_user)):
    require(user, "employee.manage")
    password_hash = hash_password(data.password)
    with request.app.state.db.transaction("hr") as tx:
        user = load_user(tx, user.employee_id)
        require(user, "employee.manage")
        # Parola belirlemek hesabı devralmaktır: İK, kendisinde olmayan ADMIN/FINANCE yetkisini bu yolla alamaz.
        if employee_id != user.employee_id and tx.one(
            "SELECT 1 AS found FROM employee_role er JOIN app_role r USING(role_id) "
            "WHERE er.employee_id=? AND r.code IN ('ADMIN','FINANCE') LIMIT 1",
            employee_id,
        ):
            raise HTTPException(403, "ADMIN veya FINANCE rolündeki bir hesabın parolası İK tarafından değiştirilemez.")
        tx.execute(
            # excluded.* okuması PostgreSQL'de password_hash üzerinde SELECT yetkisi ister; HR'de yoktur.
            "INSERT INTO user_account(employee_id,username,password_hash) VALUES(?,?,?) "
            "ON CONFLICT(employee_id) DO UPDATE SET username=?,password_hash=?",
            employee_id,
            data.username,
            password_hash,
            data.username,
            password_hash,
        )
        audit(tx, user, "user_account", employee_id, "UPDATE", new={"username": data.username})
    return {"employee_id": employee_id}


@router.put("/employees/{employee_id}/roles/{role_id}")
def assign_role(employee_id: int, role_id: int, request: Request, user: User = Depends(current_user)):
    return change_role(employee_id, role_id, request, user, False)


@router.delete("/employees/{employee_id}/roles/{role_id}")
def revoke_role(employee_id: int, role_id: int, request: Request, user: User = Depends(current_user)):
    return change_role(employee_id, role_id, request, user, True)


def change_role(employee_id, role_id, request, user, remove):
    require(user, "role.assign")
    with request.app.state.db.transaction("management") as tx:
        user = load_user(tx, user.employee_id)
        require(user, "role.assign")
        if remove:
            if employee_id == user.employee_id and tx.one(
                "SELECT 1 AS found FROM app_role WHERE role_id=? AND code='ADMIN'", role_id
            ):
                raise HTTPException(409, "Kendi ADMIN rolünüzü kaldıramazsınız; başka bir ADMIN yapmalı.")
            if not tx.execute("DELETE FROM employee_role WHERE employee_id=? AND role_id=?", employee_id, role_id):
                raise HTTPException(404, "Bu çalışanda böyle bir rol ataması yok.")
        else:
            tx.execute(
                "INSERT INTO employee_role(employee_id,role_id) VALUES(?,?) ON CONFLICT DO NOTHING",
                employee_id,
                role_id,
            )
        audit(tx, user, "employee_role", f"{employee_id}/{role_id}", "DELETE" if remove else "INSERT")
    return {"employee_id": employee_id, "role_id": role_id}


@router.put("/leave-balances/{employee_id}/{leave_type_id}/{year}")
def entitlement(
    employee_id: int,
    leave_type_id: int,
    year: int,
    data: Entitlement,
    request: Request,
    user: User = Depends(current_user),
):
    require(user, "leave.manage")
    this_year = date.today().year
    if not this_year - 5 <= year <= this_year + 5:
        raise HTTPException(422, f"İzin hakkı yılı {this_year - 5}–{this_year + 5} aralığında olmalı.")
    with request.app.state.db.transaction("hr") as tx:
        user = load_user(tx, user.employee_id)
        require(user, "leave.manage")
        tx.execute(
            "INSERT INTO leave_balance(employee_id,leave_type_id,year,entitled_days) VALUES(?,?,?,?) "
            "ON CONFLICT(employee_id,leave_type_id,year) DO UPDATE SET entitled_days=excluded.entitled_days",
            employee_id,
            leave_type_id,
            year,
            data.entitled_days,
        )
        audit(
            tx,
            user,
            "leave_balance",
            f"{employee_id}/{leave_type_id}/{year}",
            "UPDATE",
            new=data.model_dump(),
        )
    return {"entitled_days": data.entitled_days}


@router.put("/currencies/{code}/rates/{rate_date}")
def rate(code: str, rate_date: date, data: Rate, request: Request, user: User = Depends(current_user)):
    require(user, "config.manage")
    if code == "TRY":
        raise HTTPException(422, "TRY için kur girilmez; TL karşılığı her zaman 1'dir.")
    if rate_date > date.today() + timedelta(days=7):
        raise HTTPException(422, "Kur tarihi en fazla bir hafta sonrası olabilir.")
    with request.app.state.db.transaction("management") as tx:
        user = load_user(tx, user.employee_id)
        require(user, "config.manage")
        tx.execute(
            "INSERT INTO exchange_rate(currency_code,rate_date,rate_to_try) VALUES(?,?,?) "
            "ON CONFLICT(currency_code,rate_date) DO UPDATE SET rate_to_try=excluded.rate_to_try",
            code,
            rate_date,
            data.rate_to_try,
        )
        audit(tx, user, "exchange_rate", f"{code}/{rate_date}", "UPDATE", new=data.model_dump())
    return data.model_dump()


@router.put("/currencies")
def currency(data: Currency, request: Request, user: User = Depends(current_user)):
    require(user, "config.manage")
    with request.app.state.db.transaction("management") as tx:
        user = load_user(tx, user.employee_id)
        require(user, "config.manage")
        tx.execute(
            "INSERT INTO currency(currency_code,name,symbol) VALUES(?,?,?) "
            "ON CONFLICT(currency_code) DO UPDATE SET name=excluded.name,symbol=excluded.symbol",
            data.currency_code,
            data.name,
            data.symbol,
        )
        audit(tx, user, "currency", data.currency_code, "UPDATE", new=data.model_dump())
    return data.model_dump()


@router.put("/projects/{project_id}/members/{employee_id}")
def membership(
    project_id: int, employee_id: int, data: Membership, request: Request, user: User = Depends(current_user)
):
    require(user, "organization.manage")
    with request.app.state.db.transaction("management") as tx:
        user = load_user(tx, user.employee_id)
        require(user, "organization.manage")
        tx.execute(
            "INSERT INTO project_member(project_id,employee_id,joined_at,left_at,role_in_project) "
            "VALUES(?,?,?,?,?) ON CONFLICT(project_id,employee_id,joined_at) "
            "DO UPDATE SET left_at=excluded.left_at,role_in_project=excluded.role_in_project",
            project_id,
            employee_id,
            data.joined_at,
            data.left_at,
            data.role_in_project,
        )
        audit(
            tx,
            user,
            "project_member",
            f"{project_id}/{employee_id}/{data.joined_at}",
            "UPDATE",
            new=data.model_dump(),
        )
    return data.model_dump()


def register_relation(table, left, right):
    def change(left_id: int, right_id: int, request: Request, user: User = Depends(current_user)):
        require(user, "cafeteria.manage")
        with request.app.state.db.transaction("cafeteria") as tx:
            user = load_user(tx, user.employee_id)
            require(user, "cafeteria.manage")
            if request.method == "DELETE":
                if not tx.execute(f"DELETE FROM {table} WHERE {left}=? AND {right}=?", left_id, right_id):
                    raise HTTPException(404, "İlişki bulunamadı.")
            else:
                tx.execute(
                    f"INSERT INTO {table}({left},{right}) VALUES(?,?) ON CONFLICT DO NOTHING",
                    left_id,
                    right_id,
                )
            audit(
                tx, user, table, f"{left_id}/{right_id}", "DELETE" if request.method == "DELETE" else "INSERT"
            )
        return {left: left_id, right: right_id}

    for method in ("PUT", "DELETE"):
        router.add_api_route(
            f"/{table}/{{left_id}}/{{right_id}}", change, methods=[method], name=f"{table}_{method}"
        )


register_relation("menu_item", "menu_id", "dish_id")
register_relation("dish_allergen", "dish_id", "allergen_id")
