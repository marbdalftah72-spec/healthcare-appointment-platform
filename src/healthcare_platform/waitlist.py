"""Waitlist: queue for a full day, promote when a slot frees up."""
from .errors import ConflictError, NotFoundError, StateError
from .models import WaitlistEntry
from .utils import new_id, now_iso
from .validation import validate_date


class WaitlistService:
    def __init__(self, store, audit, patients, providers, notifications):
        self.store = store
        self.audit = audit
        self.patients = patients
        self.providers = providers
        self.notifications = notifications

    def join(self, patient_id, provider_id, date_str, reason="", priority=0, actor="system"):
        self.patients.get(patient_id)
        self.providers.get(provider_id)
        validate_date(date_str)
        for entry in self.store.all("waitlist"):
            if (entry["patient_id"] == patient_id and entry["provider_id"] == provider_id
                    and entry["date"] == date_str and entry["status"] == "waiting"):
                raise ConflictError("patient already on this waitlist")
        entry = WaitlistEntry(
            id=new_id("wtl"), patient_id=patient_id, provider_id=provider_id,
            date=date_str, reason=reason, priority=int(priority),
            created_at=now_iso(),
        )
        record = self.store.put("waitlist", entry.to_dict())
        self.audit.record(actor, "waitlist.join", "waitlist", entry.id)
        return record

    def queue(self, provider_id, date_str):
        rows = [r for r in self.store.all("waitlist")
                if r["provider_id"] == provider_id and r["date"] == date_str
                and r["status"] == "waiting"]
        return sorted(rows, key=lambda r: (-r["priority"], r["created_at"]))

    def next_in_line(self, provider_id, date_str):
        queue = self.queue(provider_id, date_str)
        return queue[0] if queue else None

    def promote(self, entry_id, actor="system"):
        record = self.store.get("waitlist", entry_id)
        if not record:
            raise NotFoundError(f"waitlist entry not found: {entry_id}")
        if record["status"] != "waiting":
            raise StateError("only waiting entries can be promoted")
        record = dict(record)
        record["status"] = "promoted"
        self.store.put("waitlist", record)
        self.audit.record(actor, "waitlist.promote", "waitlist", entry_id)
        self.notifications.enqueue(record["patient_id"], "A slot opened up",
                                   f"A slot on {record['date']} is now available.")
        return record

    def leave(self, entry_id, actor="system"):
        record = self.store.get("waitlist", entry_id)
        if not record:
            raise NotFoundError(f"waitlist entry not found: {entry_id}")
        record = dict(record)
        record["status"] = "removed"
        self.store.put("waitlist", record)
        self.audit.record(actor, "waitlist.leave", "waitlist", entry_id)
        return record
