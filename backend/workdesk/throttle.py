"""Bounded, process-local login budget; reservations happen before password verification."""

from collections import OrderedDict
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException


class LoginThrottle:
    def __init__(self, attempts, window, max_clients=10000):
        self.attempts, self.window, self.max_clients = attempts, window, max_clients
        self.clients = OrderedDict()
        self.lock = Lock()

    def check(self, client):
        with self.lock:
            now = monotonic()
            while self.clients and next(iter(self.clients.values()))[0] <= now:
                self.clients.popitem(last=False)
            expires, count = self.clients.get(client, (now + self.window, 0))
            if count >= self.attempts:
                self.reject(expires - now)
            if client not in self.clients and len(self.clients) >= self.max_clients:
                self.reject(next(iter(self.clients.values()))[0] - now)
            self.clients[client] = (expires, count + 1)

    @staticmethod
    def reject(delay):
        raise HTTPException(
            429,
            "Çok fazla giriş denemesi. Lütfen daha sonra tekrar deneyin.",
            headers={"Retry-After": str(max(1, ceil(delay)))},
        )
