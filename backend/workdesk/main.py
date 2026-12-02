import json
import logging
import re
from contextlib import asynccontextmanager
from datetime import date, timedelta
from io import BytesIO
from typing import Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from . import ai, workflow
from .admin import router as admin_router
from .config import Settings
from .db import Database
from .directory import router as directory_router
from .models import Chat, Decision, Delegation, ExpenseItem, LeaveCorrection, Payment, Rating, RequestInput
from .repository import audit, employee_names, insert, leave_balances, needed, owned_draft
from .security import User, current_user, issue_token, load_user, require, verify_password
from .storage import MAX_FILE, Storage
from .throttle import LoginThrottle

logger = logging.getLogger(__name__)


def rule_message(exc):
    """Veritabanı iş kuralı fonksiyonlarının (RAISE EXCEPTION) kullanıcıya yönelik mesajı; yoksa None.

    Yalnızca P0001 ve fonksiyonun yazdığı bakiye hatası (23514) iletilir. Tablo kısıtı (ad, ilişki, değer içerir),
    UNIQUE (SHA-256 vb.) ve bağlantı hataları genel mesajda kalır.
    """
    state = str(exc.args[0]) if exc.args else ""
    raw = str(exc.args[1]) if len(exc.args) > 1 else ""
    match = re.search(r"ERROR:\s*(.+?)(?:;\nError|\n|$)", raw, re.S)
    if not match or state not in {"P0001", "23514"}:
        return None
    message = match.group(1).strip()
    if "violates" in message or "relation" in message:
        return None
    return message[:200]


GENERIC_CONFLICT = "İşlem veri kısıtıyla çakıştı; değişiklikler geri alındı."
# Kullanıcının düzeltebileceği çakışmalar. Metinler sabittir; anahtar değeri (özet, kullanıcı adı) yanıta konmaz.
CONSTRAINT_MESSAGES = {
    "uq_receipt_sha256_active": "Bu fiş dosyası daha önce yüklenmiş; aynı fiş iki kez kullanılamaz.",
    "vehicle_request_vehicle_id_tstzrange_excl": "Seçilen araç bu zaman aralığında başka bir talebe atanmış.",
    "approval_delegation_delegator_id_daterange_excl": "Bu tarihlerle çakışan bir vekâletiniz zaten var.",
    "project_member_project_id_employee_id_daterange_excl": "Çalışanın bu projede çakışan bir üyelik dönemi var.",
    "user_account_username_key": "Bu kullanıcı adı kullanılıyor.",
    "employee_email_key": "Bu e-posta adresi başka bir çalışanda kayıtlı.",
    "policy_document_title_version_key": "Bu başlık ve sürümle bir doküman zaten yüklü.",
    "dish_name_key": "Bu adla bir yemek zaten var.",
    "allergen_name_key": "Bu adla bir alerjen zaten var.",
    "daily_menu_cafeteria_id_menu_date_meal_period_key": "Bu yemekhane, gün ve öğün için menü zaten var.",
    "meal_rating_menu_id_dish_id_fkey": "Bu yemek puanlandığı için menüden çıkarılamaz.",
    "employee_dept_id_fkey": "Seçilen departman bulunamadı.",
    "employee_manager_id_fkey": "Seçilen yönetici bulunamadı.",
    "leave_balance_leave_type_id_fkey": "Seçilen izin türü bulunamadı.",
    "leave_balance_employee_id_fkey": "Seçilen çalışan bulunamadı.",
    "daily_menu_cafeteria_id_fkey": "Seçilen yemekhane bulunamadı.",
    "menu_item_dish_id_fkey": "Seçilen yemek bulunamadı.",
    "menu_item_menu_id_fkey": "Seçilen menü bulunamadı.",
    "dish_allergen_dish_id_fkey": "Seçilen yemek bulunamadı.",
    "dish_allergen_allergen_id_fkey": "Seçilen alerjen bulunamadı.",
}


def conflict_message(exc):
    raw = str(exc.args[1]) if len(exc.args) > 1 else ""
    for constraint, message in CONSTRAINT_MESSAGES.items():
        if f'"{constraint}"' in raw:
            return message
    specific = rule_message(exc)
    if specific:
        return specific
    state = str(exc.args[0]) if exc.args else ""
    if state == "23503":  # yabancı anahtar: ilgili kayıt yok ya da kaydın bağlı verisi var (adlar yanıta konmaz)
        return "İlgili kayıt bulunamadı ya da bu kayıtla ilişkili veri olduğu için işlem yapılamadı."
    if state == "23505":
        return "Bu değerlerle başka bir kayıt zaten var."
    return GENERIC_CONFLICT


def error_response(exc):
    """Avoid leaking connection strings, SQL parameters, file paths or hashes."""
    if type(exc).__module__ == "pyodbc":
        state = str(exc.args[0]) if exc.args else ""
        if state.startswith("23") or state in {"40001", "40P01", "P0001"}:
            return JSONResponse(status_code=409, content={"detail": conflict_message(exc)})
        if state.startswith("22"):  # data exception: NUL byte, numeric/date overflow
            return JSONResponse(status_code=422, content={"detail": "Geçersiz veya sınır dışı bir değer gönderildi."})
        logger.error("Database error: SQLSTATE %s", state)
        return JSONResponse(
            status_code=503,
            content={"detail": "Veritabanı bağlantısı, izinleri veya gerekli DB nesnesi hazır değil."},
        )
    if isinstance(exc, OverflowError):  # 64 bit üstü kimlik/offset, 9999 sonrası tarih
        return JSONResponse(status_code=422, content={"detail": "Geçersiz veya sınır dışı bir değer gönderildi."})
    if isinstance(exc, ImportError):
        return JSONResponse(
            status_code=503,
            content={"detail": "ODBC çalışma zamanı kurulu değil; backend kurulumunu kontrol edin."},
        )
    logger.error("Unhandled backend error: %s", type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "İşlem tamamlanamadı."})


def create_app(settings=None, database=None, ai_client=None):
    settings = settings or Settings()
    database = database or Database(settings)

    @asynccontextmanager
    async def lifespan(app):
        yield
        database.close()

    app = FastAPI(title="WorkDesk", version="0.1.0", lifespan=lifespan)
    app.state.settings, app.state.db = settings, database
    app.state.ai, app.state.storage = ai_client or ai.Ollama(settings), Storage(settings.storage_dir)
    login_throttle = LoginThrottle(settings.login_max_attempts, settings.login_window_seconds)
    # app.exception_handler(Exception) Starlette'in ServerErrorMiddleware'ine gider: yanıt CORS başlığı almaz (arayüz
    # mesajı okuyamaz) ve hata yeniden fırlatılır (bağlantı kopar, SQL ayrıntısı loga yazılır). Bu yüzden hatalar
    # burada yakalanır; CORSMiddleware sonradan eklendiği için bu katmanı sarar.
    @app.middleware("http")
    async def handle_errors(request, call_next):
        try:
            return await call_next(request)
        except Exception as exc:
            return error_response(exc)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Retry-After"],
    )
    app.include_router(admin_router)
    app.include_router(directory_router)

    @app.get("/health/live", tags=["health"])
    def live():
        return {"status": "ok"}

    @app.get("/health/ready", tags=["health"])
    def ready():
        settings.secret()
        missing = []
        for pool in database.pools:
            with database.transaction(pool) as tx:
                tx.one("SELECT 1 AS ready")
        with database.transaction() as tx:
            for name in (
                "request",
                "approval_step",
                "v_department_monthly_spend",
                "v_department_approval_duration",
                "v_project_license_cost",
                "v_chatbot_menu",
                "v_chatbot_policy",
            ):
                if not tx.one("SELECT to_regclass(?) AS object", "public." + name)["object"]:
                    missing.append(name)
            if not tx.one(
                "SELECT to_regprocedure(?) AS object",
                "public.workdesk_apply_request_effect(bigint,integer,integer,boolean)",
            )["object"]:
                missing.append("workdesk_apply_request_effect")
        if missing:
            raise HTTPException(503, {"missing_database_objects": missing})
        return {"status": "ready"}

    @app.post("/auth/token", tags=["auth"])
    def login(request: Request, form: OAuth2PasswordRequestForm = Depends()):
        settings.secret()
        login_throttle.check(request.client.host if request.client else "unknown")
        with database.transaction() as tx:
            account = tx.one(
                "SELECT u.employee_id,u.password_hash FROM user_account u "
                "JOIN employee e USING(employee_id) WHERE u.username=? AND e.is_active=TRUE",
                form.username,
            )
        # bcrypt (~0,2 sn) bağlantı tutulurken çalışmamalı: eşzamanlı girişler küçük havuzu tüketip
        # oturumu açık kullanıcıların isteklerini de bekletiyordu.
        if not account or not verify_password(form.password, account["password_hash"]):
            raise HTTPException(401, "Kullanıcı adı veya parola hatalı.", headers={"WWW-Authenticate": "Bearer"})
        with database.transaction() as tx:
            tx.execute(
                "UPDATE user_account SET last_login_at=now() WHERE employee_id=?", account["employee_id"]
            )
        return {"access_token": issue_token(settings, account["employee_id"]), "token_type": "bearer"}

    @app.get("/me", tags=["auth"])
    def me(user: User = Depends(current_user)):
        with database.transaction() as tx:
            profile = needed(
                tx.one(
                    "SELECT e.employee_id,e.dept_id,e.first_name,e.last_name,d.name AS department_name "
                    "FROM employee e JOIN department d USING(dept_id) WHERE e.employee_id=?",
                    user.employee_id,
                )
            )
        return {**profile, "roles": sorted(user.roles)}

    @app.get("/me/projects", tags=["requests"])
    def my_projects(user: User = Depends(current_user)):
        with database.transaction() as tx:
            return tx.all(
                "SELECT p.project_id,p.code,p.name,pm.role_in_project"
                + workflow.CURRENT_PROJECT_MEMBERSHIP
                + " ORDER BY p.code",
                user.employee_id,
            )

    @app.post("/requests", status_code=201, tags=["requests"])
    def create_request(data: RequestInput, user: User = Depends(current_user)):
        with database.transaction() as tx:
            return workflow.save_request(tx, user, data)

    @app.put("/requests/{request_id}", tags=["requests"])
    def update_request(request_id: int, data: RequestInput, user: User = Depends(current_user)):
        with database.transaction() as tx:
            return workflow.save_request(tx, user, data, request_id)

    @app.get("/requests", tags=["requests"])
    def my_requests(
        user: User = Depends(current_user),
        limit: int = Query(50, ge=1, le=200),
        offset: int = Query(0, ge=0),
        status: Literal["DRAFT", "PENDING", "APPROVED", "REJECTED", "CANCELLED", "FULFILLED"] | None = None,
        request_type: Literal["LEAVE", "EXPENSE", "VEHICLE", "SOFTWARE"] | None = None,
    ):
        clauses, params = ["requester_id=?"], [user.employee_id]
        for column, value in (("status", status), ("request_type", request_type)):
            if value:
                clauses.append(f"{column}=?")
                params.append(value)
        with database.transaction() as tx:
            return tx.all(
                "SELECT * FROM request WHERE "
                + " AND ".join(clauses)
                + " ORDER BY request_id DESC LIMIT ? OFFSET ?",
                *params,
                limit,
                offset,
            )

    @app.get("/requests/{request_id}", tags=["requests"])
    def request_detail(request_id: int, user: User = Depends(current_user)):
        with database.transaction() as tx:
            req = workflow.visible_request(tx, user, request_id)
            pending = tx.one(
                "SELECT * FROM approval_step WHERE request_id=? AND status='PENDING'", request_id
            )
            req["can_decide"] = bool(
                req["status"] == "PENDING"
                and pending
                and workflow.step_authority(tx, user, req, pending)[0]
            )
            tables = {
                "LEAVE": "leave_request",
                "EXPENSE": "expense_request",
                "VEHICLE": "vehicle_request",
                "SOFTWARE": "software_request",
            }
            req["detail"] = tx.one(
                f"SELECT * FROM {tables[req['request_type']]} WHERE request_id=?", request_id
            )
            req["steps"] = tx.all(
                "SELECT s.*,a.code AS approver_role FROM approval_step s "
                "LEFT JOIN app_role a ON a.role_id=s.approver_role_id WHERE s.request_id=? ORDER BY s.step_no",
                request_id,
            )
            names = employee_names(
                tx,
                [req["requester_id"]]
                + [step[column] for step in req["steps"] for column in ("approver_id", "decided_by_id")],
            )
            req["requester_name"] = names.get(req["requester_id"])
            req["context"] = workflow.decision_context(
                tx, req, req["can_decide"] or req["requester_id"] == user.employee_id
            )
            for step in req["steps"]:
                step["approver_name"] = names.get(step["approver_id"])
                step["decided_by_name"] = names.get(step["decided_by_id"])
            if req["request_type"] == "EXPENSE":
                req["items"] = tx.all(
                    "SELECT * FROM expense_item WHERE request_id=? ORDER BY item_no", request_id
                )
                req["receipts"] = tx.all(
                    "SELECT file_id,item_no,mime_type,size_bytes FROM receipt_file WHERE request_id=?",
                    request_id,
                )
                # Talep sahibi ödenen tutarı, tarihi ve banka referansını görür (çalışan ajanı bulgusu).
                req["payment"] = tx.one(
                    "SELECT amount_try,paid_at,bank_ref FROM reimbursement_payment WHERE request_id=?", request_id
                )
            return req

    @app.put("/requests/{request_id}/items/{item_no}", tags=["expenses"])
    def save_item(request_id: int, item_no: int, data: ExpenseItem, user: User = Depends(current_user)):
        if not 1 <= item_no <= 100:
            raise HTTPException(422, "Kalem numarası 1–100 aralığında olmalı.")
        with database.transaction() as tx:
            user = load_user(tx, user.employee_id)
            req = owned_draft(tx, request_id, user)
            if req["request_type"] != "EXPENSE":
                raise HTTPException(409, "Bu bir masraf talebi değil.")
            if data.spent_on > tx.one("SELECT CURRENT_DATE AS today")["today"]:
                raise HTTPException(422, "Harcama tarihi bugünden ileri olamaz.")
            fields = data.model_dump()
            tx.execute(
                "INSERT INTO expense_item(request_id,item_no,"
                + ",".join(fields)
                + ") VALUES("
                + ",".join("?" for _ in range(len(fields) + 2))
                + ") ON CONFLICT(request_id,item_no) "
                "DO UPDATE SET " + ",".join(f"{c}=excluded.{c}" for c in fields),
                request_id,
                item_no,
                *fields.values(),
            )
            audit(tx, user, "expense_item", f"{request_id}/{item_no}", "UPDATE", new=fields)
        return {"request_id": request_id, "item_no": item_no}

    @app.delete("/requests/{request_id}/items/{item_no}", tags=["expenses"])
    def delete_item(request_id: int, item_no: int, user: User = Depends(current_user)):
        with database.transaction() as tx:
            user = load_user(tx, user.employee_id)
            owned_draft(tx, request_id, user)
            file = tx.one(
                "SELECT storage_path FROM receipt_file WHERE request_id=? AND item_no=?", request_id, item_no
            )
            if not tx.execute("DELETE FROM expense_item WHERE request_id=? AND item_no=?", request_id, item_no):
                raise HTTPException(404, "Masraf kalemi bulunamadı.")
            audit(tx, user, "expense_item", f"{request_id}/{item_no}", "DELETE")
        if file:
            app.state.storage.remove(file["storage_path"])
        return {"deleted": True}

    @app.put("/requests/{request_id}/items/{item_no}/receipt", tags=["expenses"])
    def receipt_upload(
        request_id: int, item_no: int, file: UploadFile = File(), user: User = Depends(current_user)
    ):
        # Ownership check before processing bytes; repeat under lock before persisting metadata.
        with database.transaction() as tx:
            owned_draft(tx, request_id, user)
        content = file.file.read(MAX_FILE + 1)
        metadata = app.state.storage.save_receipt(content)
        previous = None
        try:
            with database.transaction() as tx:
                user = load_user(tx, user.employee_id)
                owned_draft(tx, request_id, user)
                needed(
                    tx.one(
                        "SELECT item_no FROM expense_item WHERE request_id=? AND item_no=?",
                        request_id,
                        item_no,
                    ),
                    "Masraf kalemi bulunamadı.",
                )
                previous = tx.one(
                    "SELECT file_id,storage_path FROM receipt_file WHERE request_id=? AND item_no=?",
                    request_id,
                    item_no,
                )
                if previous:
                    file_id = previous["file_id"]
                    tx.execute(
                        "UPDATE receipt_file SET storage_path=?,mime_type=?,size_bytes=?,sha256=?,uploaded_at=now() "
                        "WHERE file_id=?",
                        metadata["storage_path"],
                        metadata["mime_type"],
                        metadata["size_bytes"],
                        metadata["sha256"],
                        file_id,
                    )
                else:
                    file_id = insert(
                        tx,
                        "receipt_file",
                        {"request_id": request_id, "item_no": item_no, **metadata},
                        "file_id",
                    )
                audit(
                    tx,
                    user,
                    "receipt_file",
                    file_id,
                    "UPDATE" if previous else "INSERT",
                    new={"sha256": metadata["sha256"]},
                )
        except BaseException:
            app.state.storage.remove(metadata["storage_path"])
            raise
        if previous:
            try:
                app.state.storage.remove(previous["storage_path"])
            except OSError:
                logger.warning("Replaced receipt %s: old file cleanup deferred", file_id)
        return {"file_id": file_id}

    @app.get("/receipts/{file_id}", tags=["expenses"])
    def download_receipt(file_id: int, user: User = Depends(current_user)):
        with database.transaction() as tx:
            file = needed(tx.one("SELECT * FROM receipt_file WHERE file_id=?", file_id))
            workflow.visible_request(tx, user, file["request_id"])
        path = app.state.storage.path(file["storage_path"])
        if not path.is_file():
            raise HTTPException(404, "Fiş dosyası diskte bulunamadı.")
        return FileResponse(
            path,
            media_type=file["mime_type"],
            filename=f"receipt-{file_id}{path.suffix}",
            headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
        )

    @app.post("/requests/{request_id}/submit", tags=["requests"])
    def submit_request(request_id: int, user: User = Depends(current_user)):
        with database.transaction() as tx:
            return workflow.submit(tx, user, request_id)

    @app.post("/requests/{request_id}/decision", tags=["approvals"])
    def decide(request_id: int, data: Decision, user: User = Depends(current_user)):
        with database.transaction() as tx:
            return workflow.decide(tx, user, request_id, data)

    @app.post("/requests/{request_id}/reassign", tags=["approvals"])
    def reassign(request_id: int, user: User = Depends(current_user)):
        require(user, "organization.manage")
        with database.transaction() as tx:
            return workflow.reassign(tx, user, request_id)

    @app.post("/requests/{request_id}/cancel", tags=["requests"])
    def cancel(request_id: int, user: User = Depends(current_user)):
        with database.transaction() as tx:
            return workflow.cancel(tx, user, request_id)

    @app.post("/manage/leave-requests/{request_id}/cancel", tags=["management"])
    def correct_leave(request_id: int, data: LeaveCorrection, user: User = Depends(current_user)):
        require(user, "leave.manage")
        with database.transaction() as tx:
            return workflow.cancel(tx, user, request_id, hr_reason=data.reason)

    @app.get("/approvals", tags=["approvals"])
    def approvals(
        user: User = Depends(current_user), after: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)
    ):
        with database.transaction() as tx:
            # Üç dal ayrı ayrı indeks kullanır (kişiye atanan, role atanan, vekâletten gelen). Eski tek sorgudaki OR/EXISTS bileşimi
            # bütün PENDING adımları taratıyordu: ≈ 28 bin bekleyen adımda 27 ms, her ana sayfa açılışında. Sonuç kümesi aynıdır.
            candidates = tx.all(
                "WITH cand AS ("
                "SELECT s.request_id,s.step_no,s.approver_id,s.approver_role_id,CAST(NULL AS VARCHAR(10)) AS dtype,FALSE AS via_delegation "
                "FROM approval_step s WHERE s.status='PENDING' AND s.approver_id=? "
                "UNION ALL "
                "SELECT s.request_id,s.step_no,s.approver_id,s.approver_role_id,NULL,FALSE FROM approval_step s "
                "WHERE s.status='PENDING' AND s.approver_role_id IN (SELECT er.role_id FROM employee_role er WHERE er.employee_id=?) "
                "UNION ALL "
                "SELECT s.request_id,s.step_no,s.approver_id,s.approver_role_id,d.request_type,TRUE FROM approval_delegation d "
                "JOIN approval_step s ON s.approver_id=d.delegator_id AND s.status='PENDING' "
                "WHERE d.delegate_id=? AND CURRENT_DATE BETWEEN d.start_date AND d.end_date) "
                "SELECT r.*,c.step_no,c.approver_id,c.approver_role_id FROM cand c JOIN request r USING(request_id) "
                "WHERE r.status='PENDING' AND r.requester_id<>? AND r.request_id>? "
                "AND (NOT c.via_delegation OR c.dtype IS NULL OR c.dtype=r.request_type) ORDER BY r.request_id LIMIT ?",
                user.employee_id,
                user.employee_id,
                user.employee_id,
                user.employee_id,
                after,
                limit,
            )
            items = [r for r in candidates if workflow.step_authority(tx, user, r, r)[0]]
            names = employee_names(tx, [r["requester_id"] for r in items])
            for item in items:
                item["requester_name"] = names.get(item["requester_id"])
            return {
                "items": items,
                "next_after": candidates[-1]["request_id"] if len(candidates) == limit else None,
            }

    @app.get("/approvals/history", tags=["approvals"])
    def approval_history(
        user: User = Depends(current_user), limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)
    ):
        with database.transaction() as tx:
            return tx.all(
                "SELECT s.request_id,s.step_no,s.status,s.decided_at,s.comment,s.delegation_id,"
                "r.title,r.request_type FROM approval_step s JOIN request r USING(request_id) "
                "WHERE s.decided_by_id=? AND s.status IN ('APPROVED','REJECTED') "
                "ORDER BY s.decided_at DESC,s.request_id DESC,s.step_no DESC LIMIT ? OFFSET ?",
                user.employee_id,
                limit,
                offset,
            )

    @app.get("/dashboard", tags=["dashboard"])
    def dashboard(user: User = Depends(current_user)):
        with database.transaction() as tx:
            statuses = tx.all(
                "SELECT status,COUNT(*) AS count FROM request WHERE requester_id=? GROUP BY status",
                user.employee_id,
            )
            unread = tx.one(
                "SELECT COUNT(*) AS count FROM notification WHERE recipient_id=? AND is_read=FALSE",
                user.employee_id,
            )["count"]
            today = tx.one("SELECT CURRENT_DATE AS today")["today"]
        return {
            "requests_by_status": {row["status"]: row["count"] for row in statuses},
            "unread_notifications": unread,
            "leave_balances": balances(user),
            "pending_approvals": approvals(user, after=0, limit=50),
            "today_menu": [row for row in menus(start=today, user=user) if row["menu_date"] == today],
        }

    @app.post("/requests/{request_id}/payment", tags=["expenses"])
    def payment(request_id: int, data: Payment, user: User = Depends(current_user)):
        require(user, "expense.pay")
        with database.transaction("finance") as tx:
            return workflow.pay(tx, user, request_id, data)

    @app.get("/payments/pending", tags=["expenses"])
    def pending_payments(
        user: User = Depends(current_user), limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)
    ):
        require(user, "expense.pay")
        with database.transaction("finance") as tx:
            return tx.all(
                "SELECT request_id,requester_id,title,created_at FROM request WHERE request_type='EXPENSE' "
                "AND status='APPROVED' ORDER BY request_id DESC LIMIT ? OFFSET ?",
                limit,
                offset,
            )

    @app.post("/delegations", tags=["delegations"])
    def delegate(data: Delegation, user: User = Depends(current_user)):
        require(user, "delegation.manage")
        with database.transaction() as tx:
            user = load_user(tx, user.employee_id)
            require(user, "delegation.manage")
            if data.delegate_id == user.employee_id or not workflow.active(tx, data.delegate_id):
                raise HTTPException(422, "Kendiniz dışında aktif bir çalışan seçin.")
            if data.end_date < tx.one("SELECT CURRENT_DATE AS today")["today"]:
                raise HTTPException(422, "Tamamen geçmişte kalan bir vekâlet verilemez.")
            key = insert(
                tx,
                "approval_delegation",
                {"delegator_id": user.employee_id, **data.model_dump()},
                "delegation_id",
            )
            audit(tx, user, "approval_delegation", key, "INSERT", new=data.model_dump())
            return {"delegation_id": key}

    @app.delete("/delegations/{delegation_id}", tags=["delegations"])
    def end_delegation(delegation_id: int, user: User = Depends(current_user)):
        with database.transaction() as tx:
            user = load_user(tx, user.employee_id)
            row = needed(
                tx.one(
                    "SELECT end_date,CURRENT_DATE AS today FROM approval_delegation "
                    "WHERE delegation_id=? AND delegator_id=? FOR UPDATE",
                    delegation_id,
                    user.employee_id,
                ),
                "Vekâlet bulunamadı.",
            )
            if row["end_date"] < row["today"]:
                raise HTTPException(409, "Bu vekâlet zaten sona ermiş.")
            usage = tx.one(
                "SELECT COUNT(*) AS step_count, MAX(decided_at)>=CURRENT_DATE AS used_today "
                "FROM approval_step WHERE delegation_id=?",
                delegation_id,
            )
            if usage["used_today"]:
                raise HTTPException(409, "Vekâlet bugün kullanıldığı için yarından itibaren sonlandırılabilir.")
            if not usage["step_count"]:
                tx.execute("DELETE FROM approval_delegation WHERE delegation_id=?", delegation_id)
                result = "deleted"
            else:
                # Önceki gün verilen kararlar geçerli tarih aralığında kalır.
                tx.execute(
                    "UPDATE approval_delegation SET end_date=? WHERE delegation_id=?",
                    row["today"] - timedelta(days=1),
                    delegation_id,
                )
                result = "ended"
            audit(tx, user, "approval_delegation", delegation_id, "DELETE" if result == "deleted" else "UPDATE")
        return {"delegation_id": delegation_id, "result": result}

    @app.get("/delegations", tags=["delegations"])
    def delegations(user: User = Depends(current_user)):
        with database.transaction() as tx:
            return tx.all(
                "SELECT * FROM approval_delegation WHERE delegator_id=? OR delegate_id=? "
                "ORDER BY start_date DESC LIMIT 200",
                user.employee_id,
                user.employee_id,
            )

    @app.get("/leave-balances", tags=["catalogs"])
    def balances(user: User = Depends(current_user)):
        with database.transaction() as tx:
            return leave_balances(tx, user.employee_id)

    @app.get("/licenses", tags=["catalogs"])
    def licenses(user: User = Depends(current_user)):
        with database.transaction() as tx:
            return tx.all(
                "SELECT l.*,p.vendor,p.name FROM software_license l JOIN software_product p USING(product_id) "
                "WHERE l.employee_id=? ORDER BY license_id DESC LIMIT 200",
                user.employee_id,
            )

    @app.get("/catalogs/{catalog}", tags=["catalogs"])
    def catalog(
        catalog: Literal[
            "leave_type",
            "vehicle",
            "software_product",
            "expense_category",
            "currency",
            "cafeteria",
            "app_role",
        ],
        user: User = Depends(current_user),
        limit: int = Query(100, ge=1, le=200),
        offset: int = Query(0, ge=0),
    ):
        keys = {
            "leave_type": "leave_type_id",
            "vehicle": "vehicle_id",
            "software_product": "product_id",
            "expense_category": "category_id",
            "currency": "currency_code",
            "cafeteria": "cafeteria_id",
            "app_role": "role_id",
        }
        with database.transaction() as tx:
            return tx.all(f"SELECT * FROM {catalog} ORDER BY {keys[catalog]} LIMIT ? OFFSET ?", limit, offset)

    @app.get("/vehicles/{vehicle_id}/calendar", tags=["catalogs"])
    def vehicle_calendar(vehicle_id: int, start: date, end: date, user: User = Depends(current_user)):
        if end < start or (end - start).days > 93:
            raise HTTPException(422, "Takvim aralığı 0–93 gün olmalı.")
        with database.transaction() as tx:
            return tx.all(
                "SELECT start_at,end_at FROM vehicle_request WHERE vehicle_id=? AND is_active=TRUE "
                "AND start_at<CAST(? AS date)+INTERVAL '1 day' AND end_at>CAST(? AS date) ORDER BY start_at",
                vehicle_id,
                end,
                start,
            )

    @app.get("/menus", tags=["cafeteria"])
    def menus(start: date | None = None, user: User = Depends(current_user)):
        with database.transaction() as tx:
            if start is None:
                start = tx.one("SELECT CURRENT_DATE AS today")["today"]
            rows = tx.all(
                "SELECT m.menu_id,m.menu_date,m.meal_period,c.name AS cafeteria_name,d.*,"
                "(SELECT CAST(json_agg(a.name ORDER BY a.name) AS text) FROM dish_allergen da "
                "JOIN allergen a USING(allergen_id) WHERE da.dish_id=d.dish_id) AS allergen_names,"
                "(SELECT AVG(rating) FROM meal_rating r WHERE r.menu_id=m.menu_id AND r.dish_id=d.dish_id) AS rating, "
                "mine.rating AS my_rating "
                "FROM daily_menu m JOIN cafeteria c USING(cafeteria_id) JOIN menu_item mi USING(menu_id) "
                "JOIN dish d USING(dish_id) LEFT JOIN meal_rating mine "
                "ON mine.menu_id=m.menu_id AND mine.dish_id=d.dish_id AND mine.employee_id=? "
                "WHERE m.menu_date BETWEEN ? AND ? ORDER BY m.menu_date,m.menu_id,d.dish_id",
                user.employee_id,
                start,
                start + timedelta(days=6),
            )
        for row in rows:
            names = json.loads(row["allergen_names"] or "[]")
            row["allergen_names"] = names
            row["allergens"] = ", ".join(names) if names else None
        return rows

    @app.put("/menus/{menu_id}/dishes/{dish_id}/rating", tags=["cafeteria"])
    def rate_meal(menu_id: int, dish_id: int, data: Rating, user: User = Depends(current_user)):
        with database.transaction() as tx:
            user = load_user(tx, user.employee_id)
            menu = tx.one("SELECT menu_date FROM daily_menu WHERE menu_id=?", menu_id)
            if not tx.one("SELECT 1 AS found FROM menu_item WHERE menu_id=? AND dish_id=?", menu_id, dish_id):
                raise HTTPException(404, "Bu yemek bu menüde yok.")
            if menu and menu["menu_date"] > tx.one("SELECT CURRENT_DATE AS today")["today"]:
                raise HTTPException(409, "Henüz sunulmamış bir yemek puanlanamaz.")
            tx.execute(
                "INSERT INTO meal_rating(employee_id,menu_id,dish_id,rating,comment) VALUES(?,?,?,?,?) "
                "ON CONFLICT(employee_id,menu_id,dish_id) DO UPDATE SET rating=excluded.rating,"
                "comment=excluded.comment,rated_at=now()",
                user.employee_id,
                menu_id,
                dish_id,
                data.rating,
                data.comment,
            )
            audit(
                tx,
                user,
                "meal_rating",
                f"{user.employee_id}/{menu_id}/{dish_id}",
                "UPDATE",
                new=data.model_dump(),
            )
        return data.model_dump()

    @app.get("/notifications", tags=["notifications"])
    def notifications(
        user: User = Depends(current_user), limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)
    ):
        with database.transaction() as tx:
            return tx.all(
                "SELECT * FROM notification WHERE recipient_id=? ORDER BY notification_id DESC LIMIT ? OFFSET ?",
                user.employee_id,
                limit,
                offset,
            )

    @app.put("/notifications/{notification_id}/read", tags=["notifications"])
    def read_notification(notification_id: int, user: User = Depends(current_user)):
        with database.transaction() as tx:
            row = tx.one(
                "UPDATE notification SET is_read=TRUE WHERE notification_id=? AND recipient_id=? RETURNING notification_id",
                notification_id,
                user.employee_id,
            )
            return needed(row)

    def scoped_report(user, view, order, dept_id, limit, offset):
        """Rapor view'ı; DEPT_HEAD yalnız başkanı olduğu departmanları görür. view/order sunucu sabitidir."""
        if not any(user.can(p) for p in ("report.all", "report.finance", "report.department")):
            raise HTTPException(403, "Rapor yetkisi gerekli.")
        allowed = None
        if not user.can("report.all") and not user.can("report.finance"):
            with database.transaction() as tx:
                allowed = [
                    r["dept_id"]
                    for r in tx.all("SELECT dept_id FROM department WHERE head_employee_id=?", user.employee_id)
                ]
            if dept_id is not None:
                allowed = [dept_id] if dept_id in allowed else []
            if not allowed:
                return []
        elif dept_id is not None:
            allowed = [dept_id]
        clause = " WHERE dept_id IN (" + ",".join("?" for _ in allowed) + ")" if allowed else ""
        with database.transaction("reporting") as tx:
            return tx.all(
                f"SELECT * FROM {view}{clause} ORDER BY {order} LIMIT ? OFFSET ?", *(allowed or []), limit, offset
            )

    @app.get("/reports/department-spend", tags=["reports"])
    def report(
        user: User = Depends(current_user),
        dept_id: int | None = None,
        limit: int = Query(100, ge=1, le=200),
        offset: int = Query(0, ge=0),
    ):
        return scoped_report(user, "v_department_monthly_spend", "dept_id,month DESC", dept_id, limit, offset)

    @app.get("/reports/approval-duration", tags=["reports"])
    def approval_duration(
        user: User = Depends(current_user),
        dept_id: int | None = None,
        limit: int = Query(200, ge=1, le=200),
        offset: int = Query(0, ge=0),
    ):
        return scoped_report(user, "v_department_approval_duration", "dept_id,request_type", dept_id, limit, offset)

    @app.get("/reports/license-cost", tags=["reports"])
    def license_cost(
        user: User = Depends(current_user),
        dept_id: int | None = None,
        limit: int = Query(100, ge=1, le=200),
        offset: int = Query(0, ge=0),
    ):
        return scoped_report(
            user, "v_project_license_cost", "total_cost_try DESC,project_id", dept_id, limit, offset
        )

    @app.post("/policies", tags=["assistant"])
    def policy_upload(
        file: UploadFile = File(),
        title: str = Form(min_length=1, max_length=200),
        version: str = Form(min_length=1, max_length=10),
        category: str = Form(max_length=50),
        effective_date: date = Form(),
        user: User = Depends(current_user),
    ):
        require(user, "policy.upload")
        content = file.file.read(MAX_FILE + 1)
        if len(content) > MAX_FILE:
            raise HTTPException(422, "Doküman en fazla 10 MB olabilir.")
        try:
            if content.startswith(b"%PDF-"):
                reader = PdfReader(BytesIO(content))
                if len(reader.pages) > 100:
                    raise HTTPException(422, "Doküman en fazla 100 sayfa olabilir.")
                text = "\n".join(page.extract_text() or "" for page in reader.pages)
            else:
                text = content.decode("utf-8")
        except (ValueError, UnicodeError, PdfReadError):
            raise HTTPException(422, "UTF-8 metin veya okunabilir PDF gerekli.") from None
        if len(text) > 200000:
            raise HTTPException(422, "Doküman metni 200.000 karakteri aşamaz.")
        return ai.upload_policy(
            database,
            app.state.ai,
            user,
            {"title": title, "version": version, "category": category, "effective_date": effective_date},
            text,
        )

    @app.get("/policies/{doc_id}", tags=["assistant"])
    def policy_source(doc_id: int, user: User = Depends(current_user)):
        with database.transaction("chatbot") as tx:
            rows = tx.all(
                "SELECT doc_id,chunk_no,title,version,content FROM v_chatbot_policy WHERE doc_id=? ORDER BY chunk_no",
                doc_id,
            )
            if not rows:
                raise HTTPException(404, "Mevzuat bulunamadı.")
            return rows

    @app.post("/chat/sessions", tags=["assistant"])
    def create_session(user: User = Depends(current_user)):
        with database.transaction() as tx:
            key = insert(tx, "chat_session", {"employee_id": user.employee_id}, "session_id")
            return {"session_id": key}

    @app.get("/chat/sessions", tags=["assistant"])
    def sessions(user: User = Depends(current_user)):
        with database.transaction() as tx:
            return tx.all(
                "SELECT * FROM chat_session WHERE employee_id=? ORDER BY session_id DESC LIMIT 200",
                user.employee_id,
            )

    @app.get("/chat/sessions/{session_id}/messages", tags=["assistant"])
    def history(
        session_id: int,
        user: User = Depends(current_user),
        limit: int = Query(50, ge=1, le=200),
        after: int = Query(0, ge=0),
    ):
        with database.transaction() as tx:
            ai.owned_session(tx, session_id, user)
            rows = tx.all(
                "SELECT * FROM chat_message WHERE session_id=? AND message_id>? ORDER BY message_id LIMIT ?",
                session_id,
                after,
                limit,
            )
            for row in rows:
                row["sources"] = tx.all(
                    "SELECT doc_id,chunk_no FROM chat_message_source WHERE message_id=?", row["message_id"]
                )
        # Başlık/sürüm asistanın okuyabildiği view'dan; yürürlükten kalkan dokümanda yalnız numara kalır.
        doc_ids = sorted({source["doc_id"] for row in rows for source in row["sources"]})
        if doc_ids:
            with database.transaction("chatbot") as tx:
                titles = {
                    d["doc_id"]: d
                    for d in tx.all(
                        "SELECT DISTINCT doc_id,title,version FROM v_chatbot_policy WHERE doc_id IN ("
                        + ",".join("?" for _ in doc_ids)
                        + ")",
                        *doc_ids,
                    )
                }
            for row in rows:
                for source in row["sources"]:
                    if source["doc_id"] in titles:
                        source.update({k: titles[source["doc_id"]][k] for k in ("title", "version")})
        return rows

    @app.post("/chat/sessions/{session_id}/messages", tags=["assistant"])
    def send_message(session_id: int, data: Chat, user: User = Depends(current_user)):
        return ai.chat(database, app.state.ai, user, session_id, data.message)

    return app


app = create_app()
