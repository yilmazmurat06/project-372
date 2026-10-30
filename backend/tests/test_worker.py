from contextlib import contextmanager
from unittest.mock import Mock

from workdesk.worker import run_once


def test_failed_first_page_does_not_starve_later_receipts(monkeypatch):
    tx = Mock()
    tx.one.return_value = {"last_id": 21}
    tx.all.side_effect = [[{"request_id": i} for i in range(1, 21)], [{"request_id": 21}]]
    db = Mock()

    @contextmanager
    def transaction():
        yield tx

    db.transaction = transaction
    seen = []

    def process(db, ai, storage, request_id):
        seen.append(request_id)
        if request_id <= 20:
            raise RuntimeError("Unprocessable old request")
        return True

    monkeypatch.setattr("workdesk.worker.process_receipts", process)
    assert run_once(db, Mock(), Mock()) == 1
    assert seen == list(range(1, 22))
    assert tx.all.call_args.args[1:] == (20, 21)


def test_empty_queue_does_not_call_ai(monkeypatch):
    tx, db, process = Mock(), Mock(), Mock()
    tx.one.return_value = {"last_id": None}

    @contextmanager
    def transaction():
        yield tx

    db.transaction = transaction
    monkeypatch.setattr("workdesk.worker.process_receipts", process)
    assert run_once(db, Mock(), Mock()) == 0
    process.assert_not_called()
