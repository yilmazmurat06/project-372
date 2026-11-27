import json

from fastapi import HTTPException


def needed(row, detail="Kayıt bulunamadı."):
    if row is None:
        raise HTTPException(404, detail)
    return row


def leave_balances(tx, employee_id):
    return tx.all(
        "SELECT b.*,t.name,b.entitled_days-b.used_days AS remaining_days FROM leave_balance b "
        "JOIN leave_type t USING(leave_type_id) WHERE b.employee_id=? ORDER BY year DESC,b.leave_type_id",
        employee_id,
    )


def employee_names(tx, ids):
    ids = sorted({i for i in ids if i})
    if not ids:
        return {}
    rows = tx.all(
        "SELECT employee_id,first_name,last_name FROM employee WHERE employee_id IN ("
        + ",".join("?" for _ in ids)
        + ")",
        *ids,
    )
    return {r["employee_id"]: f"{r['first_name']} {r['last_name']}" for r in rows}


def audit(tx, user, entity, key, action, old=None, new=None):
    tx.execute(
        "INSERT INTO audit_log(actor_id,entity_name,entity_id,action,old_value,new_value) "
        "VALUES(?,?,?,?,?,?)",
        user.employee_id,
        entity,
        str(key),
        action,
        json.dumps(old, default=str, ensure_ascii=False) if old is not None else None,
        json.dumps(new, default=str, ensure_ascii=False) if new is not None else None,
    )


def notify(tx, employee_id, request_id, message):
    tx.execute(
        "INSERT INTO notification(recipient_id,request_id,message) VALUES(?,?,?)",
        employee_id,
        request_id,
        message,
    )


def insert(tx, table, data, key):
    # table, column and key names are exclusively server-owned constants/model fields.
    columns = list(data)
    return tx.one(
        f"INSERT INTO {table} ({','.join(columns)}) "
        f"VALUES ({','.join('?' for _ in columns)}) RETURNING {key}",
        *data.values(),
    )[key]


def request_row(tx, request_id, lock=False):
    return needed(
        tx.one("SELECT * FROM request WHERE request_id=?" + (" FOR UPDATE" if lock else ""), request_id)
    )


def owned_draft(tx, request_id, user):
    row = request_row(tx, request_id, True)
    if row["requester_id"] != user.employee_id:
        raise HTTPException(404, "Talep bulunamadı.")
    if row["status"] != "DRAFT":
        raise HTTPException(409, "Yalnızca taslak talep düzenlenebilir.")
    return row
