"""Care provider registry and weekly availability windows."""
from .errors import NotFoundError, ValidationError
from .models import Provider
from .utils import new_id, now_iso, time_to_minutes
from .validation import (require_nonempty, validate_email, validate_money_cents,
                         validate_specialty, validate_time)

DEFAULT_AVAILABILITY = {str(day): [["09:00", "17:00"]] for day in range(5)}


class ProviderRegistry:
    def __init__(self, store, audit):
        self.store = store
        self.audit = audit

    def register(self, name, specialty, email, clinic_id="", fee_cents=5000,
                 availability=None, languages=None, rating=0.0, actor="system"):
        if clinic_id and not self.store.get("clinics", clinic_id):
            raise NotFoundError(f"clinic not found: {clinic_id}")
        provider = Provider(
            id=new_id("prv"), name=require_nonempty(name, "name"),
            specialty=validate_specialty(specialty),
            email=validate_email(email), clinic_id=clinic_id,
            fee_cents=validate_money_cents(fee_cents, "fee_cents", allow_zero=True),
            availability=self._clean_availability(availability),
            languages=list(languages or []),
            rating=max(0.0, min(5.0, float(rating))), created_at=now_iso(),
        )
        record = self.store.put("providers", provider.to_dict())
        self.audit.record(actor, "provider.register", "provider", provider.id)
        return record

    def _clean_availability(self, availability):
        if availability is None:
            return {k: [list(w) for w in v] for k, v in DEFAULT_AVAILABILITY.items()}
        cleaned = {}
        for weekday, windows in availability.items():
            if str(weekday) not in {str(d) for d in range(7)}:
                raise ValidationError(f"invalid weekday: {weekday}")
            cleaned_windows = []
            for window in windows:
                if len(window) != 2:
                    raise ValidationError("availability window must be [start, end]")
                validate_time(window[0], "window start")
                validate_time(window[1], "window end")
                if time_to_minutes(window[1]) <= time_to_minutes(window[0]):
                    raise ValidationError("availability window end must follow start")
                cleaned_windows.append([window[0], window[1]])
            cleaned[str(weekday)] = sorted(cleaned_windows)
        return cleaned

    def get(self, provider_id):
        record = self.store.get("providers", provider_id)
        if not record:
            raise NotFoundError(f"provider not found: {provider_id}")
        return record

    def set_availability(self, provider_id, availability, actor="system"):
        record = dict(self.get(provider_id))
        record["availability"] = self._clean_availability(availability)
        self.store.put("providers", record)
        self.audit.record(actor, "provider.availability", "provider", provider_id)
        return record

    def windows_for(self, provider_id, weekday):
        return self.get(provider_id)["availability"].get(str(weekday), [])

    def is_available(self, provider_id, weekday, start, end):
        return any(time_to_minutes(w[0]) <= time_to_minutes(start)
                   and time_to_minutes(end) <= time_to_minutes(w[1])
                   for w in self.windows_for(provider_id, weekday))

    def list(self, specialty=None, clinic_id=None, active_only=True):
        rows = self.store.all("providers")
        if active_only:
            rows = [r for r in rows if r["active"]]
        if specialty:
            rows = [r for r in rows if r["specialty"] == specialty.lower()]
        if clinic_id:
            rows = [r for r in rows if r["clinic_id"] == clinic_id]
        return sorted(rows, key=lambda r: (-r["rating"], r["name"].lower()))

    def search(self, query):
        needle = query.strip().lower()
        return [r for r in self.list(active_only=False)
                if needle in r["name"].lower() or needle in r["specialty"]
                or needle in " ".join(r["languages"]).lower()]
