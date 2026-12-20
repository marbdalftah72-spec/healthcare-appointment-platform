"""Clinic / facility registry."""
from .errors import NotFoundError, ValidationError
from .models import Clinic
from .utils import new_id, now_iso, time_to_minutes
from .validation import require_nonempty, validate_phone, validate_time


class ClinicRegistry:
    def __init__(self, store, audit):
        self.store = store
        self.audit = audit

    def register(self, name, city, address="", phone="", rooms=1,
                 open_time="08:00", close_time="20:00", actor="system"):
        validate_time(open_time, "open_time")
        validate_time(close_time, "close_time")
        if time_to_minutes(close_time) <= time_to_minutes(open_time):
            raise ValidationError("close_time must be after open_time")
        if not isinstance(rooms, int) or rooms < 1:
            raise ValidationError("rooms must be a positive integer")
        clinic = Clinic(
            id=new_id("cln"), name=require_nonempty(name, "name"),
            city=require_nonempty(city, "city"), address=address,
            phone=validate_phone(phone) if phone else "", rooms=rooms,
            open_time=open_time, close_time=close_time, created_at=now_iso(),
        )
        record = self.store.put("clinics", clinic.to_dict())
        self.audit.record(actor, "clinic.register", "clinic", clinic.id)
        return record

    def get(self, clinic_id):
        record = self.store.get("clinics", clinic_id)
        if not record:
            raise NotFoundError(f"clinic not found: {clinic_id}")
        return record

    def list(self, city=None, active_only=True):
        rows = self.store.all("clinics")
        if active_only:
            rows = [r for r in rows if r["active"]]
        if city:
            rows = [r for r in rows if r["city"].lower() == city.lower()]
        return sorted(rows, key=lambda r: r["name"].lower())

    def is_open_at(self, clinic_id, start, end):
        clinic = self.get(clinic_id)
        return (time_to_minutes(clinic["open_time"]) <= time_to_minutes(start)
                and time_to_minutes(end) <= time_to_minutes(clinic["close_time"]))

    def deactivate(self, clinic_id, actor="system"):
        record = dict(self.get(clinic_id))
        record["active"] = False
        self.store.put("clinics", record)
        self.audit.record(actor, "clinic.deactivate", "clinic", clinic_id)
        return record
