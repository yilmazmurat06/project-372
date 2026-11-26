from io import BytesIO
from unittest.mock import Mock

import httpx
import pytest
from fastapi import HTTPException
from PIL import Image
from pypdf import PdfWriter

from workdesk.ai import Answer, Ollama, classify_intent, upload_policy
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
    "payload",
    [
        None,
        [],
        {},
        {"response": None},
        {"response": []},
        {"response": "bad json"},
        {"response": '{"answer":"Kaynak alanı eksik."}'},
    ],
)
def test_malformed_chat_response_fails_as_validation_error(payload):
    ai = Ollama(Settings(_env_file=None))
    ai.post = Mock(return_value=payload)
    with pytest.raises(ValueError):
        ai.generate("Soru", Answer)


def test_failed_embedding_never_opens_write_transaction():
    ai, db = Mock(), Mock()
    ai.embed.side_effect = httpx.ConnectError("offline")
    with pytest.raises(HTTPException) as error:
        upload_policy(db, ai, User(10, frozenset({"HR"}), 2), {"title": "x"}, "policy text")
    assert error.value.status_code == 503
    db.transaction.assert_not_called()


@pytest.mark.parametrize("kind", ["header_only", "truncated", "empty", "encrypted"])
def test_invalid_pdf_receipts_leave_no_file(tmp_path, kind):
    writer = PdfWriter()
    if kind != "empty":
        writer.add_blank_page(width=100, height=100)
    if kind == "encrypted":
        writer.encrypt("secret")
    buffer = BytesIO()
    writer.write(buffer)
    content = buffer.getvalue()
    if kind == "header_only":
        content = b"%PDF-1.7\nnot a receipt"
    elif kind == "truncated":
        content = content[:len(content) // 2]
    with pytest.raises(HTTPException) as error:
        Storage(tmp_path).save_receipt(content)
    assert error.value.status_code == 422
    assert not list(tmp_path.iterdir())


def test_readable_pdf_receipt_is_saved(tmp_path):
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    buffer = BytesIO()
    writer.write(buffer)
    storage = Storage(tmp_path)
    result = storage.save_receipt(buffer.getvalue())
    assert result["mime_type"] == "application/pdf"
    assert storage.read(result["storage_path"]) == buffer.getvalue()


@pytest.mark.parametrize("question,intent", [
    ("Bugün yemekte ne var?", "MENU"),
    ("MENÜDE hangi alerjenler var?", "MENU"),
    ("Yemek masrafının üst limiti ne?", "POLICY"),
    ("Yemek iadesi için fiş gerekli mi?", "POLICY"),
    ("İZİN HAKKI KAÇ GÜN?", "POLICY"),
    ("Arac onayi nasil alinir?", "POLICY"),
    ("Tatilden vazgeçersem günlerim geri gelir mi?", "POLICY"),
    ("Otel parasını geri alabilir miyim?", "POLICY"),
    ("Süt alerjisi olan hangi yemeğini yememeli?", "MENU"),
    ("Doğum izni kaç haftadır?", "POLICY"),
    ("Kaç gün iznim kaldı?", "LEAVE_BALANCE"),
    ("İzin bakiyem ne kadar?", "LEAVE_BALANCE"),
    ("Kalan izin bakiyem en fazla kaç gün eksiye düşebilir?", "POLICY"),
    ("Annem hastalandı, ne yapmalıyım?", "POLICY"),
    ("Vekilim ödeme yapabilir mi?", "POLICY"),
    ("Merhaba", "OTHER"),
    ("Python kodu yazar mısın?", "OTHER"),
])
def test_assistant_intents(question, intent):
    assert classify_intent(question) == intent
