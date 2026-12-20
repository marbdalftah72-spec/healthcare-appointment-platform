"""Slot generation and availability search over booked appointments."""
from datetime import timedelta

from .models import ACTIVE_APPOINTMENT_STATUSES
from .utils import add_minutes, overlaps, time_to_minutes
from .validation import validate_date, validate_duration


class SchedulingService:
    def __init__(self, store, providers):
        self.store = store
        self.providers = providers

    def booked(self, provider_id, date_str, exclude_id=None):
        return [a for a in self.store.all("appointments")
                if a["provider_id"] == provider_id and a["date"] == date_str
                and a["status"] in ACTIVE_APPOINTMENT_STATUSES
                and a["id"] != exclude_id]

    def is_free(self, provider_id, date_str, start, end, exclude_id=None):
        return not any(overlaps(start, end, a["start"], a["end"])
                       for a in self.booked(provider_id, date_str, exclude_id))

    def slots_for_day(self, provider_id, date_str, duration_minutes=30):
        validate_duration(duration_minutes)
        day = validate_date(date_str)
        slots = []
        for window_start, window_end in self.providers.windows_for(provider_id, day.weekday()):
            cursor = window_start
            while time_to_minutes(add_minutes(cursor, duration_minutes)) <= time_to_minutes(window_end):
                end = add_minutes(cursor, duration_minutes)
                if self.is_free(provider_id, date_str, cursor, end):
                    slots.append({"date": date_str, "start": cursor, "end": end,
                                  "provider_id": provider_id})
                cursor = end
        return slots

    def find_next_available(self, provider_id, from_date, duration_minutes=30, horizon_days=30):
        start_day = validate_date(from_date)
        for offset in range(horizon_days):
            day = start_day + timedelta(days=offset)
            slots = self.slots_for_day(provider_id, day.isoformat(), duration_minutes)
            if slots:
                return slots[0]
        return None

    def find_across_providers(self, specialty, from_date, duration_minutes=30, horizon_days=14):
        results = []
        for provider in self.providers.list(specialty=specialty):
            slot = self.find_next_available(provider["id"], from_date,
                                            duration_minutes, horizon_days)
            if slot:
                slot = dict(slot)
                slot["provider_name"] = provider["name"]
                slot["fee_cents"] = provider["fee_cents"]
                results.append(slot)
        return sorted(results, key=lambda s: (s["date"], s["start"], s["fee_cents"]))
