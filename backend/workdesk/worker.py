"""Restart-safe receipt queue: AI_REVIEW rows remain pending until committed."""

import argparse
import logging
import time

from .ai import Ollama, process_receipts
from .config import Settings
from .db import Database
from .storage import Storage


def run_once(db, ai, storage):
    with db.transaction() as tx:
        upper = tx.one("SELECT MAX(request_id) AS last_id FROM request WHERE status='AI_REVIEW'")["last_id"]
    if upper is None:
        return 0
    completed = 0
    after = 0
    while after < upper:
        with db.transaction() as tx:
            pending = tx.all(
                "SELECT request_id FROM request WHERE status='AI_REVIEW' AND request_id>? AND request_id<=? "
                "ORDER BY request_id LIMIT 20",
                after,
                upper,
            )
        if not pending:
            break
        for row in pending:
            try:
                completed += bool(process_receipts(db, ai, storage, row["request_id"]))
            except Exception as exc:
                logging.error(
                    "Receipt job %s failed (%s); retained for retry", row["request_id"], type(exc).__name__
                )
        after = pending[-1]["request_id"]
    return completed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    settings = Settings()
    db, ai, storage = Database(settings), Ollama(settings), Storage(settings.storage_dir)
    try:
        while True:
            try:
                run_once(db, ai, storage)
            except Exception as exc:
                if args.once:
                    raise
                logging.error("Receipt queue unavailable (%s); retrying", type(exc).__name__)
            if args.once:
                break
            time.sleep(5)
    finally:
        db.close()


if __name__ == "__main__":
    main()
