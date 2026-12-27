"""Private credential database and short-lived, memory-only management sessions."""

import hashlib
import os
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from functools import wraps
from pathlib import Path


class AuthError(ValueError):
    def __init__(self, message, status=400, code="INVALID_PASSWORD"):
        super().__init__(message)
        self.status, self.code = status, code


@contextmanager
def connection(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        fd = os.open(path, os.O_CREAT | os.O_WRONLY, 0o600)
        os.close(fd)
    db = sqlite3.connect(path, timeout=10)
    try:
        with db:
            yield db
    finally:
        db.close()


def password_hash(password):
    if not isinstance(password, str) or not 12 <= len(password) <= 1024:
        raise AuthError("Management password must contain 12–1024 characters")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
    return salt.hex() + ":" + digest.hex()


def verify(password, encoded):
    if not isinstance(password, str) or not 1 <= len(password) <= 1024:
        return False
    salt, expected = encoded.split(":")
    actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1, dklen=32)
    return secrets.compare_digest(actual, bytes.fromhex(expected))


def locked(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self.lock:
            return method(self, *args, **kwargs)
    return call


class ManagementAuth:
    session_seconds = 1800

    def __init__(self, path):
        self.path = Path(path)
        self.sessions, self.attempts = {}, {}
        self.lock = threading.RLock()
        with connection(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS administrator (id INTEGER PRIMARY KEY CHECK(id=1), password_hash TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS desktop_devices (digest TEXT PRIMARY KEY, expires REAL)")

    def initialized(self):
        with connection(self.path) as db:
            return db.execute("SELECT 1 FROM administrator WHERE id=1").fetchone() is not None

    def limit(self, peer):
        now = time.monotonic()
        self.attempts = {key: value for key, value in self.attempts.items() if value[0] > now - 60}
        for name, maximum in (("all", 100), ("peer:" + peer, 10)):
            started, count = self.attempts.get(name, (now, 0))
            if count >= maximum:
                raise AuthError("Too many login attempts; try again later", 429, "AUTH_RATE_LIMITED")
            self.attempts[name] = started, count + 1

    @locked
    def issue(self):
        now = time.monotonic()
        self.sessions = {key: expiry for key, expiry in self.sessions.items() if expiry > now}
        if len(self.sessions) >= 128:
            self.sessions.pop(next(iter(self.sessions)))
        token = "localasr_admin_" + secrets.token_urlsafe(32)
        self.sessions[hashlib.sha256(token.encode()).hexdigest()] = now + self.session_seconds
        return {"token": token, "expiresInMs": self.session_seconds * 1000}

    @locked
    def setup(self, password):
        encoded = password_hash(password)
        with connection(self.path) as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM administrator WHERE id=1").fetchone():
                raise AuthError("Management password already initialized", 409, "ALREADY_INITIALIZED")
            db.execute("INSERT INTO administrator VALUES (1,?)", (encoded,))
        return self.issue()

    @locked
    def login(self, password):
        with connection(self.path) as db:
            row = db.execute("SELECT password_hash FROM administrator WHERE id=1").fetchone()
        if row is None:
            raise AuthError("Initialize management first", 409, "SETUP_REQUIRED")
        if not verify(password, row[0]):
            raise AuthError("Invalid management password", 401, "AUTH_FAILED")
        return self.issue()

    @locked
    def remember(self, session):
        if not self.authorized(session):
            raise AuthError("Sign in again", 401, "AUTH_FAILED")
        token = secrets.token_urlsafe(32)
        with connection(self.path) as db:
            db.execute("DELETE FROM desktop_devices WHERE expires<=?", (time.time(),))
            db.execute("INSERT INTO desktop_devices VALUES (?,?)",
                       (hashlib.sha256(token.encode()).hexdigest(), time.time() + 30 * 86400))
        return token

    @locked
    def desktop_login(self, token):
        with connection(self.path) as db:
            if not db.execute(
                "SELECT 1 FROM desktop_devices WHERE digest=? AND expires>?",
                (hashlib.sha256(token.encode()).hexdigest(), time.time())
            ).fetchone():
                raise AuthError("Saved login expired. Enter your password.", 401, "AUTH_FAILED")
        return self.issue()

    @locked
    def authorized(self, token):
        return self.sessions.get(hashlib.sha256(token.encode()).hexdigest(), 0) > time.monotonic()

    @locked
    def logout(self, token):
        self.sessions.pop(hashlib.sha256(token.encode()).hexdigest(), None)

    @locked
    def change(self, current, password):
        encoded = password_hash(password)
        with connection(self.path) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT password_hash FROM administrator WHERE id=1").fetchone()
            if row is None or not verify(current, row[0]):
                raise AuthError("Invalid management password", 401, "AUTH_FAILED")
            db.execute("UPDATE administrator SET password_hash=? WHERE id=1", (encoded,))
            db.execute("DELETE FROM desktop_devices")
        self.sessions.clear()
        return self.issue()
