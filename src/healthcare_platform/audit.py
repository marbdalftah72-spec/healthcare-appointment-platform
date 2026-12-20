"""Append-only audit trail for every mutating operation."""
from .models import AuditEntry
from .utils import new_id, now_iso


class AuditLog:
    def __init__(self, store):
        self.store = store

    def record(self, actor, action, entity, entity_id, detail=""):
        entry = AuditEntry(
            id=new_id("aud"), actor=actor or "system", action=action,
            entity=entity, entity_id=entity_id, detail=detail,
            created_at=now_iso(),
        )
        return self.store.put("audit", entry.to_dict())

    def list(self, entity=None, actor=None, limit=None):
        rows = self.store.all("audit")
        if entity:
            rows = [r for r in rows if r["entity"] == entity]
        if actor:
            rows = [r for r in rows if r["actor"] == actor]
        rows.sort(key=lambda r: r["created_at"])
        return rows[-limit:] if limit else rows

    def count(self):
        return self.store.count("audit")
