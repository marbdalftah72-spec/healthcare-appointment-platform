"""Persistence: in-memory collections with atomic JSON save/load."""
import json
import os
import tempfile

COLLECTIONS = (
    "patients", "providers", "clinics", "appointments",
    "invoices", "notifications", "waitlist", "audit",
)


class DataStore:
    """Holds every collection as an id -> dict mapping."""

    def __init__(self, path=None):
        self.path = path
        self.data = {name: {} for name in COLLECTIONS}
        if path and os.path.exists(path):
            self.load(path)

    def collection(self, name):
        if name not in self.data:
            raise KeyError(f"unknown collection: {name}")
        return self.data[name]

    def put(self, name, record):
        self.collection(name)[record["id"]] = record
        return record

    def get(self, name, record_id):
        return self.collection(name).get(record_id)

    def remove(self, name, record_id):
        return self.collection(name).pop(record_id, None)

    def all(self, name):
        return list(self.collection(name).values())

    def count(self, name):
        return len(self.collection(name))

    def snapshot(self):
        return {name: dict(records) for name, records in self.data.items()}

    def save(self, path=None):
        target = path or self.path
        if not target:
            raise ValueError("no path configured for save")
        directory = os.path.dirname(os.path.abspath(target))
        os.makedirs(directory, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(self.data, handle, ensure_ascii=False, indent=2, sort_keys=True)
            os.replace(tmp, target)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
        self.path = target
        return target

    def load(self, path=None):
        source = path or self.path
        if not source or not os.path.exists(source):
            raise FileNotFoundError(source)
        with open(source, encoding="utf-8") as handle:
            raw = json.load(handle)
        self.data = {name: dict(raw.get(name, {})) for name in COLLECTIONS}
        self.path = source
        return self

    def clear(self):
        self.data = {name: {} for name in COLLECTIONS}
