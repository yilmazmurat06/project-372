"""Read endpoints for delegation, employee administration and project membership."""

from fastapi import APIRouter, Depends, Query, Request

from .repository import leave_balances, needed
from .security import User, current_user, require

router = APIRouter(tags=["directory"])

EMPLOYEE_SUMMARY = (
    "e.employee_id,e.first_name,e.last_name,e.dept_id,d.name AS department_name,"
    "j.name AS job_title,e.is_active"
)
EMPLOYEE_JOINS = (
    " FROM employee e JOIN department d USING(dept_id) JOIN job_title j USING(job_title_id) "
    "LEFT JOIN user_account u USING(employee_id) "
)


@router.get("/employees")
def employees(
    request: Request,
    user: User = Depends(current_user),
    q: str = Query("", max_length=120),
    limit: int = Query(20, ge=1, le=50),
    include_inactive: bool = False,
):
    manager = user.can("employee.manage") or user.can("role.assign")
    # For delegation, only a different employee with an active account can act.
    filters, params = [], []
    if not manager:
        require(user, "delegation.manage")
        filters.append("u.employee_id IS NOT NULL AND e.employee_id<>?")
        params.append(user.employee_id)
    if not manager or not include_inactive:
        filters.append("e.is_active=TRUE")
    term = q.strip()
    if term:
        pattern = "%" + term.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
        filters.append(
            "((e.first_name || ' ' || e.last_name) ILIKE ? ESCAPE '!' OR u.username ILIKE ? ESCAPE '!')"
        )
        params.extend([pattern, pattern])
    where = "WHERE " + " AND ".join(filters) if filters else ""
    with request.app.state.db.transaction() as tx:
        return tx.all(
            "SELECT "
            + EMPLOYEE_SUMMARY
            + EMPLOYEE_JOINS
            + where
            + " ORDER BY e.last_name,e.first_name,e.employee_id LIMIT ?",
            *params,
            limit,
        )


@router.get("/employees/{employee_id}")
def employee_detail(employee_id: int, request: Request, user: User = Depends(current_user)):
    hr = user.can("employee.manage")
    if not hr:
        require(user, "role.assign")
    with request.app.state.db.transaction("hr" if hr else "management") as tx:
        columns = (
            EMPLOYEE_SUMMARY
            + ",e.job_title_id,u.employee_id IS NOT NULL AS has_account,u.username,u.last_login_at"
        )
        if hr:
            columns += ",e.email,e.phone,e.hire_date,e.manager_id,e.employment_type"
        employee = needed(tx.one("SELECT " + columns + EMPLOYEE_JOINS + "WHERE e.employee_id=?", employee_id))
        employee["roles"] = tx.all(
            "SELECT r.role_id,r.code FROM employee_role er JOIN app_role r USING(role_id) "
            "WHERE er.employee_id=? ORDER BY r.code",
            employee_id,
        )
        return employee


@router.get("/employees/{employee_id}/leave-balances")
def employee_balances(employee_id: int, request: Request, user: User = Depends(current_user)):
    require(user, "leave.manage")
    with request.app.state.db.transaction("hr") as tx:
        needed(tx.one("SELECT employee_id FROM employee WHERE employee_id=?", employee_id))
        return leave_balances(tx, employee_id)


@router.get("/projects")
def projects(
    request: Request,
    user: User = Depends(current_user),
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    require(user, "organization.manage")
    with request.app.state.db.transaction("management") as tx:
        return tx.all(
            "SELECT p.*,d.name AS department_name,e.first_name AS lead_first_name,e.last_name AS lead_last_name "
            "FROM project p JOIN department d USING(dept_id) JOIN employee e ON e.employee_id=p.lead_employee_id "
            "ORDER BY p.code LIMIT ? OFFSET ?",
            limit,
            offset,
        )


@router.get("/projects/{project_id}/members")
def project_members(
    project_id: int,
    request: Request,
    user: User = Depends(current_user),
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    require(user, "organization.manage")
    with request.app.state.db.transaction("management") as tx:
        needed(tx.one("SELECT project_id FROM project WHERE project_id=?", project_id))
        return tx.all(
            "SELECT pm.employee_id,e.first_name,e.last_name,pm.joined_at,pm.left_at,pm.role_in_project "
            "FROM project_member pm JOIN employee e USING(employee_id) WHERE pm.project_id=? "
            "ORDER BY e.last_name,e.first_name,pm.employee_id,pm.joined_at DESC LIMIT ? OFFSET ?",
            project_id,
            limit,
            offset,
        )
