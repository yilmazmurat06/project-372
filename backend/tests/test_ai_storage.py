from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from io import BytesIO
from unittest.mock import Mock

import httpx
import pytest
from fastapi import HTTPException
from PIL import Image
from workdesk.ai import Ollama, ReceiptReading, compare_receipt, process_receipts, upload_policy
from workdesk.config import Settings
from workdesk.security import User
from workdesk.storage import Storage


def test_valid_receipt_and_path_confinement(tmp_path):
    buffer = BytesIO()
    Image.new("RGB", (8, 8)).save(buffer, format="PNG")
    storage = Storage(tmp_path)
    first = storage.save_receipt(buffer.getvalue())
    second = storage.save_receipt(buffer.getvalue())
    assert first["sha256"] == second["sha256"]
    assert first["storage_path"] != second["storage_path"]
    assert storage.read(first["storage_path"]) == buffer.getvalue()
    with pytest.raises(HTTPException):
        storage.read("../secret")
    with pytest.raises(HTTPException):
        storage.save_receipt(b"<script>not-an-image</script>")


@pytest.mark.parametrize("amount,decision", [(Decimal("10.00"), "PASS"), (Decimal("11.00"), "SUSPICIOUS")])
def test_receipt_comparison(amount, decision):
    reading = ReceiptReading(
        amount=amount, currency="TRY", spent_on=date(2026, 10, 30), merchant="Cafe", confidence=0.9
    )
    item = {
        "amount": Decimal("10.00"),
        "currency_code": "TRY",
        "spent_on": date(2026, 10, 30),
        "merchant": "cafe",
    }
    assert compare_receipt(reading, item)[0] == decision
    reading.amount = None
    assert compare_receipt(reading, item)[0] == "UNREADABLE"


def test_embedding_dimension_is_enforced():
    ai = Ollama(Settings(_env_file=None))
    ai.post = Mock(return_value={"embeddings": [[1.0] * 3]})
    with pytest.raises(ValueError):
        ai.embed(["test"])
    ai.post.return_value = {"embeddings": [[1.0] * 768]}
    assert len(ai.embed(["test"])[0]) == 768


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {},
        {"embeddings": None},
        {"embeddings": [None]},
        {"embeddings": [[True] * 768]},
        {"embeddings": [[float("nan")] * 768]},
    ],
)
def test_malformed_embeddings_fail_as_validation_errors(payload):
    ai = Ollama(Settings(_env_file=None))
    ai.post = Mock(return_value=payload)
    with pytest.raises(ValueError):
        ai.embed(["test"])


@pytest.mark.parametrize(
    "payload", [None, [], {}, {"response": None}, {"response": []}, {"response": "bad json"}]
)
def test_malformed_receipt_response_fails_as_validation_error(payload):
    ai = Ollama(Settings(_env_file=None))
    ai.post = Mock(return_value=payload)
    with pytest.raises(ValueError):
        ai.receipt(b"image", "image/png")


def test_failed_embedding_never_opens_write_transaction():
    ai, db = Mock(), Mock()
    ai.embed.side_effect = httpx.ConnectError("offline")
    with pytest.raises(HTTPException) as error:
        upload_policy(db, ai, User(10, frozenset({"HR"}), 2), {"title": "x"}, "policy text")
    assert error.value.status_code == 503
    db.transaction.assert_not_called()


def test_ai_outage_hands_request_to_human_outside_ai_transaction(tmp_path):
    tx = Mock()
    req = {"request_id": 1, "requester_id": 10, "status": "AI_REVIEW"}
    tx.one.side_effect = [req, req, {"step_no": 1, "approver_id": 20, "approver_role_id": None}]
    tx.all.return_value = [{"file_id": 3, "storage_path": "x.png", "mime_type": "image/png"}]
    active = []

    @contextmanager
    def transaction():
        active.append(True)
        try:
            yield tx
        finally:
            active.pop()

    db, ai = Mock(), Mock()
    db.transaction = transaction
    ai.settings.vision_model = "local-test"
    storage = Storage(tmp_path)
    (tmp_path / "x.png").write_bytes(b"image")

    def offline(*args):
        assert not active
        raise httpx.ConnectError("offline")

    ai.receipt.side_effect = offline
    assert process_receipts(db, ai, storage, 1)
    checks = [c.args for c in tx.execute.call_args_list if "INSERT INTO receipt_ai_check" in c.args[0]]
    assert len(checks) == 1 and checks[0][7] == "UNREADABLE"
    assert any("status='PENDING'" in c.args[0] for c in tx.execute.call_args_list)


def test_retried_ai_job_does_not_duplicate_results(tmp_path):
    tx, db, ai = Mock(), Mock(), Mock()
    tx.one.return_value = {"status": "PENDING"}

    @contextmanager
    def transaction():
        yield tx

    db.transaction = transaction
    assert not process_receipts(db, ai, Storage(tmp_path), 1)
    ai.receipt.assert_not_called()
    tx.execute.assert_not_called()
