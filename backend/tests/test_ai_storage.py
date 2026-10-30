from io import BytesIO
from unittest.mock import Mock

import httpx
import pytest
from fastapi import HTTPException
from PIL import Image

from workdesk.ai import Answer, Ollama, upload_policy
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
    "payload", [None, [], {}, {"response": None}, {"response": []}, {"response": "bad json"}]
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
