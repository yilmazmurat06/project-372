"""Katman 5c: bildirimler ve denetim kaydı.

İkisi de elle uydurulmaz; talep simülasyonundaki gerçek olaylardan türetilir. Böylece bir bildirimin ya da
denetim satırının zamanı, kişisi ve talebi her zaman veriyle tutarlıdır.

Bildirim:   adım açıldığında onaylayıcıya (rol adımında karar veren ya da rolün bir üyesi),
            talep sonuçlandığında talep sahibine, masraf ödendiğinde talep sahibine.
Denetim:    talep oluşturma, onay kararları, izin bakiyesi değişimi (functions.sql biçimiyle),
            lisans açma ve ödeme. created_at sırasıyla yüklenir (audit_log.created_at BRIN indeksi için).
"""

import random
from datetime import datetime, timedelta

from .db import Loader
from .org import Org
from .requests import TR, Simulator

TYPE_NAME = {"LEAVE": "izin", "EXPENSE": "masraf", "VEHICLE": "araç", "SOFTWARE": "yazılım"}
OUTCOME_TEXT = {"APPROVED": "onaylandı", "FULFILLED": "tamamlandı", "REJECTED": "reddedildi"}
ROLE_CODE = {4: "HR", 5: "FINANCE", 7: "ADMIN"}


def _clip(text: str, n: int = 255) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def load(loader: Loader, rng: random.Random, org: Org, sim: Simulator) -> None:
    print("== Katman 5c: bildirimler ve denetim kaydı")
    now = datetime.now(TR).replace(microsecond=0)
    month_ago = now - timedelta(days=30)
    role_members = {rid: sorted(org.roles[code]) for rid, code in ROLE_CODE.items()}
    paid = {p[0]: p for p in sim.payments}

    notes: list[tuple] = []

    def note(who: int, rid: int, text: str, at: datetime) -> None:
        read = rng.random() < (0.98 if at < month_ago else 0.4)
        notes.append((who, rid, _clip(text), read, at))

    audit: list[tuple] = []
    used: dict[tuple[int, int, int], int] = {}  # izin bakiyesi: (çalışan, tür, yıl) -> kullanılan gün (sırayla)

    for r in sim.requests:
        kind = TYPE_NAME[r.rtype]
        audit.append((r.requester_id, "request", str(r.request_id), "INSERT", None,
                      f"type={r.rtype},status=DRAFT", r.created_at))
        for s in r.steps:
            if s.activated_at is not None:
                who = s.approver_id or s.decided_by or rng.choice(
                    [m for m in role_members[s.role_id] if m != r.requester_id])
                note(who, r.request_id, f"Onayınızı bekleyen {kind} talebi: {r.title}", s.activated_at)
            if s.status in ("APPROVED", "REJECTED"):
                audit.append((s.decided_by, "approval_step", f"{r.request_id}/{s.step_no}", "UPDATE",
                              "status=PENDING", f"status={s.status}", s.decided_at))
        final = r.steps[-1].decided_at if r.steps and r.steps[-1].status == "APPROVED" else r.closed_at
        if r.status in OUTCOME_TEXT and final:
            shown = "onaylandı" if r.rtype == "EXPENSE" else OUTCOME_TEXT[r.status]
            note(r.requester_id, r.request_id, f"{r.title} talebiniz {shown}.", final)
        if r.request_id in paid:
            _, amount, paid_at, payer, ref = paid[r.request_id]
            tl = f"{amount:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")  # 1.234,50 biçimi
            note(r.requester_id, r.request_id, f"{tl} TL masraf ödemeniz hesabınıza gönderildi ({ref}).", paid_at)
            audit.append((payer, "reimbursement_payment", str(r.request_id), "INSERT", None,
                          f"amount_try={amount},bank_ref={ref}", paid_at))

    # İzin bakiyesi: son onay sırasıyla, functions.sql'in yazdığı biçimde (used_days=eski -> used_days=yeni)
    leaves = sorted((r for r in sim.requests if r.rtype == "LEAVE" and r.sub["balance_applied"]),
                    key=lambda r: r.steps[-1].decided_at)
    for r in leaves:
        key = (r.requester_id, r.sub["leave_type_id"], r.sub["start_date"].year)
        before = used.get(key, 0)
        used[key] = before + r.sub["day_count"]
        audit.append((r.steps[-1].decided_by, "leave_balance", "/".join(map(str, key)), "UPDATE",
                      f"used_days={before}", f"used_days={used[key]}", r.steps[-1].decided_at))
    # Lisans: talep başına bir satır (functions.sql gibi)
    seen = set()
    for product, emp, rid, day, end, unit in sim.licenses:
        if rid in seen:
            continue
        seen.add(rid)
        r = sim.requests[rid - 1]
        audit.append((r.steps[-1].decided_by, "software_license", str(rid), "INSERT", None,
                      f"seats={r.sub['seat_count']},unit_monthly_cost={unit}", r.steps[-1].decided_at))

    notes.sort(key=lambda n: n[4])
    audit.sort(key=lambda a: a[6])
    loader.copy("notification", ["recipient_id", "request_id", "message", "is_read", "created_at"], notes)
    loader.copy("audit_log", ["actor_id", "entity_name", "entity_id", "action", "old_value", "new_value", "created_at"], audit)
