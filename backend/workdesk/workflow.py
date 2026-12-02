from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException

from .repository import audit, insert, needed, notify, owned_draft, request_row
from .security import load_user, require


def active(tx, employee_id):
    return (
        employee_id is not None
        and tx.one(
            "SELECT e.employee_id FROM employee e JOIN user_account u USING(employee_id) "
            "WHERE e.employee_id=? AND e.is_active=TRUE",
            employee_id,
        )
        is not None
    )


def role_members(tx, role_id, requester_id):
    return tx.all(
        "SELECT e.employee_id FROM employee_role er JOIN employee e USING(employee_id) "
        "JOIN user_account u USING(employee_id) WHERE er.role_id=? "
        "AND e.is_active=TRUE AND e.employee_id<>?",
        role_id,
        requester_id,
    )


def role_target(tx, code, requester_id):
    role = tx.one("SELECT role_id FROM app_role WHERE code=?", code)
    if role and role_members(tx, role["role_id"], requester_id):
        return None, role["role_id"]
    if code != "ADMIN":
        return role_target(tx, "ADMIN", requester_id)
    raise HTTPException(409, "Uygun onaylayıcı veya aktif yedek ADMIN yok; yönetici müdahalesi gerekli.")


def resolve_person(tx, req, kind, previous=()):
    employee = needed(
        tx.one("SELECT manager_id,dept_id FROM employee WHERE employee_id=?", req["requester_id"])
    )
    if kind == "PROJECT_LEAD":
        person = employee["manager_id"]
        if req["project_id"]:
            project = tx.one("SELECT lead_employee_id FROM project WHERE project_id=?", req["project_id"])
            person = project["lead_employee_id"] if project else None
        if person == req["requester_id"]:
            person = employee["manager_id"]
        return person if person != req["requester_id"] and active(tx, person) else None
    dept_id, visited = employee["dept_id"], set()
    while dept_id and dept_id not in visited:
        visited.add(dept_id)
        dept = tx.one("SELECT head_employee_id,parent_dept_id FROM department WHERE dept_id=?", dept_id)
        if not dept:
            break
        person = dept["head_employee_id"]
        if person != req["requester_id"] and person not in previous and active(tx, person):
            return person
        dept_id = dept["parent_dept_id"]
    return None


def delegation_for(tx, person, actor, request_type, *, lock=False):
    query = (
        "SELECT delegation_id FROM approval_delegation "
        "WHERE delegator_id=? AND delegate_id=? AND CURRENT_DATE BETWEEN start_date AND end_date "
        "AND (request_type IS NULL OR request_type=?)"
    )
    # Hold the delegation until the decision commits so ending it sees the recorded decision.
    row = tx.one(query + (" FOR SHARE" if lock else ""), person, actor, request_type)
    return row["delegation_id"] if row else None


def step_authority(tx, user, req, step, *, lock_delegation=False):
    """Return (authorized, delegation id); role delegation never grants role membership."""
    if req["requester_id"] == user.employee_id:
        return False, None
    if step["approver_role_id"]:
        member = tx.one(
            "SELECT 1 AS found FROM employee_role WHERE employee_id=? AND role_id=?",
            user.employee_id,
            step["approver_role_id"],
        )
        return bool(member), None
    person = step["approver_id"]
    if not active(tx, person):
        return False, None
    rule = tx.one(
        "SELECT approver_kind FROM approval_rule WHERE request_type=? AND step_no=?",
        req["request_type"],
        step["step_no"],
    )
    if not rule or rule["approver_kind"] not in {"PROJECT_LEAD", "DEPT_HEAD"}:
        return False, None
    previous = tx.all(
        "SELECT approver_id FROM approval_step WHERE request_id=? AND step_no<?",
        req["request_id"],
        step["step_no"],
    )
    if resolve_person(tx, req, rule["approver_kind"], [r["approver_id"] for r in previous]) != person:
        return False, None  # Organization changed: explicit reassignment is required.
    if person == user.employee_id:
        return True, None
    delegation = delegation_for(tx, person, user.employee_id, req["request_type"], lock=lock_delegation)
    return delegation is not None, delegation


def can_read(tx, user, req):
    if req["requester_id"] == user.employee_id:
        return True
    # Servis yetkisi yalnızca ilgili işlemin başladığı durumlarda okuma verir; başkasının taslağı görünmez.
    if (
        req["request_type"] == "EXPENSE"
        and req["status"] in {"APPROVED", "FULFILLED"}
        and user.can("expense.pay")
    ):
        return True
    if (
        req["request_type"] in {"VEHICLE", "SOFTWARE"}
        and req["status"] != "DRAFT"
        and user.can("asset.manage")
    ):
        return True
    steps = tx.all("SELECT * FROM approval_step WHERE request_id=?", req["request_id"])
    return any(step_authority(tx, user, req, step)[0] for step in steps)


def visible_request(tx, user, request_id):
    req = request_row(tx, request_id)
    if not can_read(tx, user, req):
        raise HTTPException(404, "Talep bulunamadı.")
    return req


CURRENT_PROJECT_MEMBERSHIP = (
    " FROM project_member pm JOIN project p USING(project_id) "
    "WHERE pm.employee_id=? AND pm.joined_at<=CURRENT_DATE "
    "AND (pm.left_at IS NULL OR pm.left_at>CURRENT_DATE) AND p.status='ACTIVE'"
)


def validate_project(tx, project_id, employee_id):
    if project_id is not None and not tx.one(
        "SELECT 1 AS found" + CURRENT_PROJECT_MEMBERSHIP + " AND pm.project_id=?",
        employee_id,
        project_id,
    ):
        raise HTTPException(403, "Yalnızca aktif üyesi olduğunuz proje için talep açabilirsiniz.")


def save_request(tx, user, data, request_id=None):
    creating = request_id is None
    user = load_user(tx, user.employee_id)
    require(user, "request.create")
    validate_project(tx, data.project_id, user.employee_id)
    common = data.model_dump(include={"request_type", "title", "description", "priority", "project_id"})
    kind = data.request_type.lower()
    detail = getattr(data, kind).model_dump()
    if request_id is None:
        request_id = insert(tx, "request", {**common, "requester_id": user.employee_id}, "request_id")
        insert(tx, f"{kind}_request", {"request_id": request_id, **detail}, "request_id")
    else:
        old = owned_draft(tx, request_id, user)
        if old["request_type"] != data.request_type:
            raise HTTPException(409, "Taslağın türü değiştirilemez.")
        # Tür değişmez (yukarıda doğrulandı); UPDATE'e girmemesi workdesk_app'e request_type yetkisi gerektirmez.
        editable = {k: v for k, v in common.items() if k != "request_type"}
        tx.execute(
            "UPDATE request SET "
            + ",".join(f"{k}=?" for k in editable)
            + ",updated_at=now() WHERE request_id=?",
            *editable.values(),
            request_id,
        )
        tx.execute(
            f"UPDATE {kind}_request SET " + ",".join(f"{k}=?" for k in detail) + " WHERE request_id=?",
            *detail.values(),
            request_id,
        )
    audit(tx, user, "request", request_id, "INSERT" if creating else "UPDATE", new=common)
    return request_row(tx, request_id)


def expense_total(tx, request_id, require_receipts=True):
    items = tx.all(
        "SELECT i.*, f.file_id, CASE WHEN i.currency_code='TRY' THEN 1 ELSE "
        "(SELECT rate_to_try FROM exchange_rate x WHERE x.currency_code=i.currency_code "
        "AND x.rate_date<=i.spent_on ORDER BY x.rate_date DESC LIMIT 1) END AS rate "
        "FROM expense_item i LEFT JOIN receipt_file f USING(request_id,item_no) "
        "WHERE i.request_id=? ORDER BY i.item_no",
        request_id,
    )
    if not items or (require_receipts and any(not i["file_id"] for i in items)):
        raise HTTPException(409, "En az bir masraf kalemi ve her kalem için fiş gerekli.")
    if any(i["rate"] is None for i in items):
        raise HTTPException(409, "Masraf tarihinde veya öncesinde gerekli döviz kuru bulunamadı.")
    return sum((Decimal(str(i["amount"])) * Decimal(str(i["rate"])) for i in items), Decimal(0))


def decision_context(tx, req, deciding):
    """Karar için gereken türetilmiş bilgiler. Talebi görebilen herkese tutarlar; izin bakiyesi ve boş araçlar
    yalnızca talep sahibine ya da o anda karar verebilen kişiye."""
    kind, key = req["request_type"], req["request_id"]
    if kind == "EXPENSE":
        rows = tx.all(
            "SELECT i.item_no,i.amount,c.max_per_item,CASE WHEN i.currency_code='TRY' THEN 1 ELSE "
            "(SELECT rate_to_try FROM exchange_rate x WHERE x.currency_code=i.currency_code "
            "AND x.rate_date<=i.spent_on ORDER BY x.rate_date DESC LIMIT 1) END AS rate "
            "FROM expense_item i JOIN expense_category c USING(category_id) WHERE i.request_id=? ORDER BY i.item_no",
            key,
        )
        items, total = {}, Decimal(0)
        for row in rows:
            amount = None if row["rate"] is None else Decimal(str(row["amount"])) * Decimal(str(row["rate"]))
            if amount is not None:
                total += amount
            limit = row["max_per_item"]
            items[row["item_no"]] = {
                "amount_try": None if amount is None else amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                "category_limit": limit,
                "rate_to_try": None if row["rate"] is None else Decimal(str(row["rate"])),  # karar veren kuru görür (finans ajanı bulgusu)
                "over_limit": limit is not None and amount is not None and amount > Decimal(str(limit)),
            }
        return {"items": items, "total_try": total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)}
    if kind == "SOFTWARE":
        row = tx.one(
            "SELECT p.monthly_cost,s.seat_count,s.duration_months FROM software_request s "
            "JOIN software_product p USING(product_id) WHERE s.request_id=?",
            key,
        )
        if not row:
            return {}
        monthly = Decimal(str(row["monthly_cost"])) * row["seat_count"]
        return {"monthly_try": monthly, "total_try": monthly * row["duration_months"]}
    if not deciding:
        return {}
    if kind == "LEAVE":
        leave = tx.one("SELECT leave_type_id,start_date,day_count FROM leave_request WHERE request_id=?", key)
        balance = leave and tx.one(
            "SELECT entitled_days,used_days FROM leave_balance WHERE employee_id=? AND leave_type_id=? AND year=?",
            req["requester_id"],
            leave["leave_type_id"],
            leave["start_date"].year,
        )
        if not balance:
            return {}
        remaining = balance["entitled_days"] - balance["used_days"]
        # Onaylanmış talepte gün zaten düşülmüştür; "sonrası" yalnızca bekleyen talep için anlamlıdır.
        after = remaining - leave["day_count"] if req["status"] in {"DRAFT", "PENDING"} else remaining
        return {"year": leave["start_date"].year, "remaining_days": remaining, "remaining_after": after}
    if kind == "VEHICLE" and req["status"] == "PENDING":
        rows = tx.all(
            "SELECT v.vehicle_id FROM vehicle v WHERE v.status='AVAILABLE' AND NOT EXISTS ("
            "SELECT 1 FROM vehicle_request o JOIN vehicle_request mine ON mine.request_id=? "
            "WHERE o.vehicle_id=v.vehicle_id AND o.is_active=TRUE AND o.request_id<>mine.request_id "
            "AND o.start_at<mine.end_at AND o.end_at>mine.start_at) ORDER BY v.vehicle_id",
            key,
        )
        return {"free_vehicle_ids": [row["vehicle_id"] for row in rows]}
    return {}


def activate_next(tx, req):
    step = tx.one(
        "SELECT * FROM approval_step WHERE request_id=? AND status='WAITING' "
        "ORDER BY step_no LIMIT 1 FOR UPDATE",
        req["request_id"],
    )
    if not step:
        return False
    tx.execute(
        "UPDATE approval_step SET status='PENDING',activated_at=now() WHERE request_id=? AND step_no=?",
        req["request_id"],
        step["step_no"],
    )
    recipients = (
        [{"employee_id": step["approver_id"]}]
        if step["approver_id"]
        else role_members(tx, step["approver_role_id"], req["requester_id"])
    )
    for recipient in recipients:
        notify(tx, recipient["employee_id"], req["request_id"], "Onayınızı bekleyen yeni bir talep var.")
    if step["approver_id"]:
        for delegate in tx.all(
            "SELECT delegate_id FROM approval_delegation WHERE delegator_id=? AND delegate_id<>? "
            "AND CURRENT_DATE BETWEEN start_date AND end_date AND (request_type IS NULL OR request_type=?)",
            step["approver_id"],
            req["requester_id"],
            req["request_type"],
        ):
            notify(
                tx, delegate["delegate_id"], req["request_id"], "Vekil olarak onayınızı bekleyen yeni bir talep var."
            )
    return True


def check_leave(tx, employee_id, request_id):
    """Son onayda takılacak (bakiye satırı yok) veya günü iki kez düşecek (çakışma) izni gönderimde reddet."""
    # Aynı çalışanın eşzamanlı iki gönderimi birbirini görmeden çakışma kontrolünü geçmesin.
    tx.execute("SELECT pg_advisory_xact_lock(1, CAST(? AS integer))", employee_id)
    leave = needed(
        tx.one("SELECT leave_type_id,start_date,end_date FROM leave_request WHERE request_id=?", request_id)
    )
    if not tx.one(
        "SELECT 1 AS found FROM leave_balance WHERE employee_id=? AND leave_type_id=? AND year=?",
        employee_id,
        leave["leave_type_id"],
        leave["start_date"].year,
    ):
        raise HTTPException(
            409, f"{leave['start_date'].year} yılı için bu izin türünde bakiyeniz tanımlı değil; İK'ya başvurun."
        )
    other = tx.one(
        "SELECT r.request_id FROM request r JOIN leave_request l USING(request_id) "
        "WHERE r.requester_id=? AND r.request_id<>? AND r.status IN ('PENDING','APPROVED') "
        "AND l.start_date<=? AND l.end_date>=? LIMIT 1",
        employee_id,
        request_id,
        leave["end_date"],
        leave["start_date"],
    )
    if other:
        raise HTTPException(409, f"Bu tarihler #{other['request_id']} numaralı izin talebinizle çakışıyor.")


def submit(tx, user, request_id):
    user = load_user(tx, user.employee_id)
    req = owned_draft(tx, request_id, user)
    validate_project(tx, req["project_id"], user.employee_id)
    amount = Decimal(0)
    if req["request_type"] == "EXPENSE":
        amount = expense_total(tx, request_id)
        if amount >= Decimal("10000000000"):  # reimbursement_payment.amount_try NUMERIC(12,2)
            raise HTTPException(409, "Masrafın TL toplamı ödenebilecek üst sınırı aşıyor; tutarları kontrol edin.")
    elif req["request_type"] == "LEAVE":
        check_leave(tx, user.employee_id, request_id)
    elif req["request_type"] == "VEHICLE":
        if tx.one("SELECT 1 AS found FROM vehicle_request WHERE request_id=? AND end_at<=now()", request_id):
            raise HTTPException(409, "Geçmiş bir zaman aralığı için araç istenemez.")
    elif req["request_type"] == "SOFTWARE":
        row = needed(
            tx.one(
                "SELECT p.monthly_cost*s.seat_count AS amount FROM software_request s "
                "JOIN software_product p USING(product_id) WHERE s.request_id=?",
                request_id,
            )
        )
        amount = row["amount"]
    rules = tx.all("SELECT * FROM approval_rule WHERE request_type=? ORDER BY step_no", req["request_type"])
    previous, count = [], 0
    for rule in rules:
        if rule["min_amount"] is not None and amount <= rule["min_amount"]:
            continue
        person, role = None, None
        if rule["approver_kind"] in {"PROJECT_LEAD", "DEPT_HEAD"}:
            person = resolve_person(tx, req, rule["approver_kind"], previous)
        else:
            person, role = role_target(tx, rule["approver_kind"], user.employee_id)
        if person is None and role is None:
            person, role = role_target(tx, "ADMIN", user.employee_id)
        tx.execute(
            "INSERT INTO approval_step(request_id,step_no,approver_id,approver_role_id) VALUES(?,?,?,?)",
            request_id,
            rule["step_no"],
            person,
            role,
        )
        if person:
            previous.append(person)
        count += 1
    if count == 0:
        raise HTTPException(409, "Bu talep için uygulanabilir onay kuralı yok.")
    status = "PENDING"
    tx.execute("UPDATE request SET status=?,updated_at=now() WHERE request_id=?", status, request_id)
    activate_next(tx, req)
    audit(tx, user, "request", request_id, "UPDATE", "DRAFT", status)
    return {"request_id": request_id, "status": status}


def source_effect(tx, req, user, vehicle_id=None, cancel=False):
    """DB-owned restricted function contract; no privileged pool switching/fallback SQL."""
    if req["request_type"] in {"LEAVE", "SOFTWARE", "VEHICLE"}:
        result = tx.one(
            "SELECT public.workdesk_apply_request_effect(CAST(? AS bigint), "
            "CAST(? AS integer), CAST(? AS integer), CAST(? AS boolean)) AS status",
            req["request_id"],
            user.employee_id,
            vehicle_id,
            cancel,
        )
        allowed = (
            {"CANCELLED"} if cancel else {"FULFILLED" if req["request_type"] == "SOFTWARE" else "APPROVED"}
        )
        if not result or result["status"] not in allowed:
            raise HTTPException(503, "Veritabanı iş akışı fonksiyonu geçersiz sonuç verdi.")
        return result["status"]
    return "APPROVED"


DECISION_NOTICE = {
    "PENDING": "Talebiniz bir onay adımını geçti; sıradaki onay bekleniyor.",
    "APPROVED": "Talebiniz onaylandı.",
    "REJECTED": "Talebiniz reddedildi.",
    "FULFILLED": "Talebiniz onaylandı ve tamamlandı.",
}


def decide(tx, user, request_id, data):
    req = request_row(tx, request_id, True)
    user = load_user(tx, user.employee_id)
    if req["status"] != "PENDING":
        raise HTTPException(409, "Talep onay beklemiyor.")
    step = needed(
        tx.one("SELECT * FROM approval_step WHERE request_id=? AND status='PENDING' FOR UPDATE", request_id)
    )
    permitted, delegation = step_authority(tx, user, req, step, lock_delegation=True)
    if not permitted:
        # Kullanıcı bu talebin önceki bir adımında onaylayıcıydıysa (kişi ya da rol olarak) talep, karar ekranı açıkken başka bir
        # onaylayıcıyla (ya da kendi kararıyla) sıradaki adıma geçmiş demektir; "yetkiniz yok" yerine durumu söyleyen 409 döner.
        earlier = tx.one(
            "SELECT 1 AS found FROM approval_step s WHERE s.request_id=? AND s.step_no<? AND (s.approver_id=? OR s.decided_by_id=? "
            "OR s.approver_role_id IN (SELECT role_id FROM employee_role WHERE employee_id=?)) LIMIT 1",
            request_id,
            step["step_no"],
            user.employee_id,
            user.employee_id,
            user.employee_id,
        )
        if earlier:
            raise HTTPException(409, "Bu talepteki adımınız zaten işlendi; talep sıradaki adıma geçti.")
        raise HTTPException(403, "Bu adımda karar verme yetkiniz yok.")
    if data.vehicle_id is not None and (req["request_type"] != "VEHICLE" or data.decision != "APPROVED"):
        raise HTTPException(422, "Araç seçimi yalnızca araç onayında kullanılabilir.")
    if data.vehicle_id is not None and tx.one(
        "SELECT step_no FROM approval_step WHERE request_id=? AND status='WAITING' LIMIT 1", request_id
    ):
        raise HTTPException(422, "Araç yalnızca son onay adımında seçilir.")
    # "Düzeltme iste" kayıtlarda rettir (karar geçmişi korunur); gerekçe ve bildirim düzeltme istendiğini söyler.
    revise = data.decision == "REVISE"
    decision = "REJECTED" if revise else data.decision
    comment = f"Düzeltme istendi: {data.comment}" if revise else data.comment
    tx.execute(
        "UPDATE approval_step SET status=?,decided_by_id=?,delegation_id=?,decided_at=now(),comment=? "
        "WHERE request_id=? AND step_no=?",
        decision,
        user.employee_id,
        delegation,
        comment,
        request_id,
        step["step_no"],
    )
    status = "PENDING"
    if decision == "REJECTED":
        status = "REJECTED"
        tx.execute(
            "UPDATE approval_step SET status='SKIPPED' WHERE request_id=? AND status='WAITING'", request_id
        )
        if req["request_type"] == "VEHICLE":
            tx.execute("UPDATE vehicle_request SET is_active=FALSE WHERE request_id=?", request_id)
    elif not activate_next(tx, req):
        if req["request_type"] == "VEHICLE" and data.vehicle_id is None:
            raise HTTPException(422, "Son araç onayında bir araç seçilmelidir.")
        status = source_effect(tx, req, user, data.vehicle_id)
    tx.execute(
        "UPDATE request SET status=?,updated_at=now(), "
        "closed_at=CASE WHEN ?='PENDING' THEN NULL ELSE now() END WHERE request_id=?",
        status,
        status,
        request_id,
    )
    audit(
        tx,
        user,
        "approval_step",
        f"{request_id}/{step['step_no']}",
        "UPDATE",
        "PENDING",
        {"decision": data.decision, "delegation_id": delegation},
    )
    notice = DECISION_NOTICE[status]
    if status == "REJECTED" and not revise and comment:
        notice = f"{notice[:-1]}: {comment}"[:255]  # ret gerekçesi bildirimde de görünür (lider ajanı bulgusu)
    if revise:
        followup = " — düzeltip yeniden başvurabilirsiniz."
        available = 255 - len(followup)  # notification.message
        excerpt = comment if len(comment) <= available else comment[:available - 1].rstrip() + "…"
        notice = excerpt + followup
    notify(tx, req["requester_id"], request_id, notice)
    if delegation:
        outcome = {"APPROVED": "onay", "REJECTED": "ret", "REVISE": "düzeltme isteği"}[data.decision]
        notify(tx, step["approver_id"], request_id, f"Vekiliniz adınıza karar verdi: {outcome}.")
    return {"request_id": request_id, "status": status}


def cancel(tx, user, request_id, hr_reason=None):
    req = request_row(tx, request_id, True)
    user = load_user(tx, user.employee_id)
    if hr_reason is not None:
        require(user, "leave.manage")
        if req["request_type"] != "LEAVE" or req["status"] != "APPROVED":
            raise HTTPException(409, "İK düzeltmesi yalnızca onaylı izin için yapılabilir.")
        if req["requester_id"] == user.employee_id:
            raise HTTPException(403, "Kendi izninizin düzeltmesini başka bir İK çalışanı yapmalı.")
    elif req["requester_id"] != user.employee_id:
        raise HTTPException(404, "Talep bulunamadı.")
    if req["status"] not in {"DRAFT", "PENDING", "APPROVED"}:
        raise HTTPException(409, "Talep bu durumda iptal edilemez.")
    if req["status"] == "APPROVED" and req["request_type"] == "LEAVE":
        leave = tx.one("SELECT start_date,CURRENT_DATE AS today FROM leave_request WHERE request_id=?", request_id)
        if hr_reason is None and leave["start_date"] <= leave["today"]:
            raise HTTPException(409, "Başlamış izin iptal edilemez; düzeltme için İK'ya başvurun.")
        source_effect(tx, req, user, cancel=True)
    if req["request_type"] == "VEHICLE":
        tx.execute("UPDATE vehicle_request SET is_active=FALSE WHERE request_id=?", request_id)
    # İptali onay kutusunda bekleyen ve daha önce onaylayan kişiler de öğrenir.
    steps = tx.all("SELECT * FROM approval_step WHERE request_id=?", request_id)
    informed = {s["decided_by_id"] for s in steps if s["status"] == "APPROVED"}
    for step in steps:
        if step["status"] == "PENDING":
            if step["approver_id"]:
                informed.add(step["approver_id"])
            else:
                informed.update(
                    m["employee_id"] for m in role_members(tx, step["approver_role_id"], req["requester_id"])
                )
    for person in sorted(informed - {None, req["requester_id"], user.employee_id}):
        notify(tx, person, request_id, "Onayınızla ilgili bir talep iptal edildi.")
    tx.execute(
        "UPDATE approval_step SET status='SKIPPED' WHERE request_id=? AND status IN ('WAITING','PENDING')",
        request_id,
    )
    tx.execute(
        "UPDATE request SET status='CANCELLED',updated_at=now(),closed_at=now() WHERE request_id=?",
        request_id,
    )
    audit(tx, user, "request", request_id, "UPDATE", req["status"], "CANCELLED")
    if hr_reason is not None:
        audit(tx, user, "leave_request", request_id, "UPDATE", new={"reason": hr_reason, "status": "CANCELLED"})
    notify(tx, req["requester_id"], request_id, "Talep İK düzeltmesiyle iptal edildi." if hr_reason else "Talep iptal edildi.")
    return {"request_id": request_id, "status": "CANCELLED"}


def pay(tx, user, request_id, data):
    user = load_user(tx, user.employee_id)
    require(user, "expense.pay")
    req = request_row(tx, request_id, True)
    if req["request_type"] != "EXPENSE":
        raise HTTPException(409, "Yalnızca masraf talepleri ödenir.")
    if req["status"] == "FULFILLED":
        raise HTTPException(409, "Bu masraf zaten ödenmiş.")
    if req["status"] == "PENDING":
        raise HTTPException(409, "Onay zinciri tamamlanmadan ödeme yapılamaz.")
    if req["status"] != "APPROVED":
        raise HTTPException(409, "Yalnızca onaylanmış masraf ödenebilir.")
    if tx.one("SELECT payment_id FROM reimbursement_payment WHERE request_id=?", request_id):
        raise HTTPException(409, "Bu masraf zaten ödenmiş.")
    amount = expense_total(tx, request_id).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    payment_id = insert(
        tx,
        "reimbursement_payment",
        {
            "request_id": request_id,
            "amount_try": amount,
            "paid_by": user.employee_id,
            "bank_ref": data.bank_ref,
        },
        "payment_id",
    )
    tx.execute(
        "UPDATE request SET status='FULFILLED',updated_at=now(),closed_at=now() WHERE request_id=?",
        request_id,
    )
    audit(tx, user, "reimbursement_payment", payment_id, "INSERT", new={"amount_try": amount})
    notify(tx, req["requester_id"], request_id, "Masraf ödemeniz kaydedildi.")
    return {"payment_id": payment_id, "amount_try": amount}


def reassign(tx, user, request_id):
    """Recover a stale assignment using current rules; ADMIN cannot pick itself arbitrarily."""
    req = request_row(tx, request_id, True)
    user = load_user(tx, user.employee_id)
    require(user, "organization.manage")
    if req["status"] != "PENDING":
        raise HTTPException(409, "Yalnızca bekleyen talebin aktif adımı yeniden atanabilir.")
    step = needed(
        tx.one("SELECT * FROM approval_step WHERE request_id=? AND status='PENDING' FOR UPDATE", request_id)
    )
    rule = needed(
        tx.one(
            "SELECT approver_kind FROM approval_rule WHERE request_type=? AND step_no=?",
            req["request_type"],
            step["step_no"],
        ),
        "Onay kuralı bulunamadı.",
    )
    person, role = None, None
    if rule["approver_kind"] in {"PROJECT_LEAD", "DEPT_HEAD"}:
        previous = tx.all(
            "SELECT approver_id FROM approval_step WHERE request_id=? AND step_no<?",
            request_id,
            step["step_no"],
        )
        person = resolve_person(tx, req, rule["approver_kind"], [r["approver_id"] for r in previous])
    else:
        person, role = role_target(tx, rule["approver_kind"], req["requester_id"])
    if person is None and role is None:
        person, role = role_target(tx, "ADMIN", req["requester_id"])
    tx.execute(
        "UPDATE approval_step SET approver_id=?,approver_role_id=?,activated_at=now() "
        "WHERE request_id=? AND step_no=?",
        person,
        role,
        request_id,
        step["step_no"],
    )
    recipients = [{"employee_id": person}] if person else role_members(tx, role, req["requester_id"])
    for recipient in recipients:
        notify(
            tx,
            recipient["employee_id"],
            request_id,
            "Bekleyen onay adımı güncel kurallarla size yönlendirildi.",
        )
    audit(
        tx,
        user,
        "approval_step",
        f"{request_id}/{step['step_no']}",
        "UPDATE",
        {"approver_id": step["approver_id"], "approver_role_id": step["approver_role_id"]},
        {"approver_id": person, "approver_role_id": role},
    )
    return {
        "request_id": request_id,
        "step_no": step["step_no"],
        "approver_id": person,
        "approver_role_id": role,
    }
