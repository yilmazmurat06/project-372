from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException

from workdesk.throttle import LoginThrottle


def test_login_budget_expires_and_does_not_extend_on_rejection(monkeypatch):
    now = [100.0]
    monkeypatch.setattr("workdesk.throttle.monotonic", lambda: now[0])
    throttle = LoginThrottle(2, 60)
    throttle.check("a")
    throttle.check("a")
    now[0] = 101.1
    with pytest.raises(HTTPException) as error:
        throttle.check("a")
    assert error.value.status_code == 429
    assert error.value.headers == {"Retry-After": "59"}
    throttle.check("b")
    now[0] = 160.0
    throttle.check("a")


def test_login_budget_is_atomic_for_concurrent_attempts():
    throttle = LoginThrottle(3, 60)

    def attempt(_):
        try:
            throttle.check("a")
            return 200
        except HTTPException as error:
            return error.status_code

    with ThreadPoolExecutor(max_workers=8) as workers:
        statuses = list(workers.map(attempt, range(20)))
    assert statuses.count(200) == 3
    assert statuses.count(429) == 17


def test_client_capacity_cannot_evict_active_login_budget(monkeypatch):
    now = [0]
    monkeypatch.setattr("workdesk.throttle.monotonic", lambda: now[0])
    throttle = LoginThrottle(1, 60, max_clients=2)
    throttle.check("a")
    throttle.check("b")
    for client in ("c", "a"):
        with pytest.raises(HTTPException):
            throttle.check(client)
    now[0] = 60
    throttle.check("c")
    assert len(throttle.clients) == 1
