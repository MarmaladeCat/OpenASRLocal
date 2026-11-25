"""Product-owned recognition credentials; only digests are persisted."""

import hashlib
import json
import secrets
from datetime import datetime, timezone
from pathlib import Path

from .security import connection


def timestamp():
    return datetime.now(timezone.utc).isoformat()


class AccessKeys:
    def __init__(self, path, legacy_path=None):
        self.path = Path(path)
        with connection(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS recognition_keys (id INTEGER PRIMARY KEY CHECK(id=1), records TEXT NOT NULL)")
            row = db.execute("SELECT records FROM recognition_keys WHERE id=1").fetchone()
        self.records = json.loads(row[0]) if row else []
        legacy = Path(legacy_path) if legacy_path else None
        migrate = row is None and legacy and legacy.exists()
        if migrate:
            self.records = json.loads(legacy.read_text(encoding="utf-8"))
        if not isinstance(self.records, list) or any(
            not isinstance(item, dict) or not {"id", "name", "digest", "enabled", "created_at", "revoked_at"} <= item.keys()
            for item in self.records
        ):
            raise ValueError("invalid recognition key store")
        if migrate:
            self._save(self.records)
            legacy.unlink()

    def _save(self, records):
        with connection(self.path) as db:
            db.execute("INSERT OR REPLACE INTO recognition_keys VALUES (1,?)", (json.dumps(records),))
        self.records = records

    def public(self):
        return [{key: value for key, value in item.items() if key != "digest"} for item in self.records]

    @staticmethod
    def name(value):
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100 or any(ord(c) < 32 for c in value):
            raise ValueError("key name must contain 1..100 characters without controls")
        return value.strip()

    def create(self, body):
        if not isinstance(body, dict) or set(body) != {"name"}:
            raise ValueError("expected key name")
        name = self.name(body["name"])
        token = "olasr_" + secrets.token_urlsafe(32)
        record = {"id": secrets.token_hex(12), "name": name,
                  "digest": hashlib.sha256(token.encode()).hexdigest(), "enabled": True,
                  "created_at": timestamp(), "revoked_at": None}
        self._save([*self.records, record])
        return {"key": token, "credential": self.public()[-1]}

    def change(self, identifier, body=None):
        record = next((item for item in self.records if item["id"] == identifier), None)
        if record is None:
            raise ValueError("unknown recognition key")
        updated = dict(record)
        if body is None:
            updated.update(enabled=False, revoked_at=record["revoked_at"] or timestamp())
        else:
            if not isinstance(body, dict) or not body or set(body) - {"name", "enabled"}:
                raise ValueError("expected name or enabled")
            if record["revoked_at"]:
                raise ValueError("revoked keys cannot be changed")
            if "name" in body:
                updated["name"] = self.name(body["name"])
            if "enabled" in body:
                if type(body["enabled"]) is not bool:
                    raise ValueError("enabled must be boolean")
                updated["enabled"] = body["enabled"]
        self._save([updated if item["id"] == identifier else item for item in self.records])

    def accepts(self, token):
        digest = hashlib.sha256(token.encode()).hexdigest()
        return any(secrets.compare_digest(item["digest"], digest) and item["enabled"]
                   and not item["revoked_at"] for item in self.records)
