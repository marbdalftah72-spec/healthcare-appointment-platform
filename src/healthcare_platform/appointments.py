"""Appointment lifecycle: book, reschedule, cancel, check in, complete."""
from datetime import date as date_type

from .errors import ConflictError, NotFoundError, StateError, ValidationError
from .models import ACTIVE_APPOINTMENT_STATUSES, Appointment
from .utils import add_minutes, new_id, now_iso, overlaps
from .validation import validate_date, validate_duration, validate_time

TRANSITIONS = {
    "scheduled": {"checked_in", "cancelled", "no_show"},
    "checked_in": {"completed", "cancelled", "no_show"},
    "completed": set(),
    "cancelled": set(),
    "no_show": set(),
}


class AppointmentService:
    def __init__(self, store, audit, patients, providers, clinics, notifications, today=None):
        self.store = store
        self.audit = audit
        self.patients = patients
        self.providers = providers
        self.clinics = clinics
        self.notifications = notifications
        self._today = today  # callable or date, injectable for tests

    def _current_date(self):
        if callable(self._today):
            return self._today()
        return self._today or date_type.today()

    def get(self, appointment_id):
        record = self.store.get("appointments", appointment_id)
        if not record:
            raise NotFoundError(f"appointment not found: {appointment_id}")
        return record

    def _check_conflicts(self, patient_id, provider_id, date_str, start, end, exclude_id=None):
        for other in self.store.all("appointments"):
            if other["date"] != date_str or other["status"] not in ACTIVE_APPOINTMENT_STATUSES:
                continue
            if other["id"] == exclude_id:
                continue
            if not overlaps(start, end, other["start"], other["end"]):
                continue
            if other["provider_id"] == provider_id:
                raise ConflictError("provider already booked at that time")
            if other["patient_id"] == patient_id:
                raise ConflictError("patient already has an appointment at that time")

    def book(self, patient_id, provider_id, clinic_id, date_str, start,
             duration_minutes=30, reason="", actor="system", allow_past=False):
        patient = self.patients.get(patient_id)
        provider = self.providers.get(provider_id)
        clinic = self.clinics.get(clinic_id)
        if not patient["active"]:
            raise StateError("patient is inactive")
        if not provider["active"]:
            raise StateError("provider is inactive")
        if not clinic["active"]:
            raise StateError("clinic is inactive")
        day = validate_date(date_str)
        validate_time(start, "start")
        validate_duration(duration_minutes)
        if not allow_past and day < self._current_date():
            raise ValidationError("cannot book in the past")
        end = add_minutes(start, duration_minutes)
        if not self.providers.is_available(provider_id, day.weekday(), start, end):
            raise ConflictError("provider is not available at that time")
        if not self.clinics.is_open_at(clinic_id, start, end):
            raise ConflictError("clinic is closed at that time")
        self._check_conflicts(patient_id, provider_id, date_str, start, end)
        appointment = Appointment(
            id=new_id("apt"), patient_id=patient_id, provider_id=provider_id,
            clinic_id=clinic_id, date=date_str, start=start, end=end,
            reason=reason, created_at=now_iso(), updated_at=now_iso(),
        )
        record = self.store.put("appointments", appointment.to_dict())
        self.audit.record(actor, "appointment.book", "appointment", appointment.id,
                          f"{date_str} {start}")
        self.notifications.enqueue(
            patient_id, "Appointment confirmed",
            f"Your appointment on {date_str} at {start} is confirmed.")
        return record

    def _transition(self, appointment_id, target, actor):
        record = dict(self.get(appointment_id))
        if target not in TRANSITIONS[record["status"]]:
            raise StateError(f"cannot move {record['status']} -> {target}")
        record["status"] = target
        record["updated_at"] = now_iso()
        self.store.put("appointments", record)
        self.audit.record(actor, f"appointment.{target}", "appointment", appointment_id)
        return record

    def cancel(self, appointment_id, actor="system", reason=""):
        record = self._transition(appointment_id, "cancelled", actor)
        self.notifications.enqueue(record["patient_id"], "Appointment cancelled",
                                   reason or "Your appointment was cancelled.")
        return record

    def check_in(self, appointment_id, actor="system"):
        return self._transition(appointment_id, "checked_in", actor)

    def complete(self, appointment_id, actor="system", notes=""):
        record = self._transition(appointment_id, "completed", actor)
        if notes:
            record = dict(record)
            record["notes"] = notes
            self.store.put("appointments", record)
        return record

    def mark_no_show(self, appointment_id, actor="system"):
        return self._transition(appointment_id, "no_show", actor)

    def reschedule(self, appointment_id, new_date, new_start,
                   duration_minutes=None, actor="system", allow_past=False):
        record = dict(self.get(appointment_id))
        if record["status"] != "scheduled":
            raise StateError("only scheduled appointments can be rescheduled")
        from .utils import time_to_minutes
        if duration_minutes is None:
            duration_minutes = time_to_minutes(record["end"]) - time_to_minutes(record["start"])
        day = validate_date(new_date)
        validate_time(new_start, "start")
        validate_duration(duration_minutes)
        if not allow_past and day < self._current_date():
            raise ValidationError("cannot reschedule into the past")
        new_end = add_minutes(new_start, duration_minutes)
        if not self.providers.is_available(record["provider_id"], day.weekday(), new_start, new_end):
            raise ConflictError("provider is not available at that time")
        if not self.clinics.is_open_at(record["clinic_id"], new_start, new_end):
            raise ConflictError("clinic is closed at that time")
        self._check_conflicts(record["patient_id"], record["provider_id"],
                              new_date, new_start, new_end, exclude_id=appointment_id)
        record.update(date=new_date, start=new_start, end=new_end, updated_at=now_iso())
        self.store.put("appointments", record)
        self.audit.record(actor, "appointment.reschedule", "appointment", appointment_id,
                          f"{new_date} {new_start}")
        self.notifications.enqueue(record["patient_id"], "Appointment rescheduled",
                                   f"Moved to {new_date} at {new_start}.")
        return record

    def list(self, patient_id=None, provider_id=None, clinic_id=None,
             date_str=None, status=None):
        rows = self.store.all("appointments")
        for key, value in (("patient_id", patient_id), ("provider_id", provider_id),
                           ("clinic_id", clinic_id), ("date", date_str),
                           ("status", status)):
            if value:
                rows = [r for r in rows if r[key] == value]
        return sorted(rows, key=lambda r: (r["date"], r["start"]))

    def upcoming_for_patient(self, patient_id, from_date=None):
        floor = (from_date or self._current_date().isoformat())
        return [r for r in self.list(patient_id=patient_id)
                if r["date"] >= floor and r["status"] in ACTIVE_APPOINTMENT_STATUSES]
