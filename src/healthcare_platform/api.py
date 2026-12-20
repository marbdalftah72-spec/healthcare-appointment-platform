"""API-like interface: a framework-free request dispatcher.

``handle(method, path, payload)`` returns ``(status_code, body_dict)`` so it
can be mounted behind any HTTP framework or exercised directly in tests.
"""
import re

from .errors import ConflictError, NotFoundError, PlatformError, StateError, ValidationError


class Api:
    def __init__(self, platform):
        self.platform = platform
        self.routes = [
            ("GET", r"^/health$", self._health),
            ("GET", r"^/stats$", self._stats),
            ("POST", r"^/patients$", self._create_patient),
            ("GET", r"^/patients$", self._list_patients),
            ("GET", r"^/patients/(?P<id>[^/]+)$", self._get_patient),
            ("POST", r"^/clinics$", self._create_clinic),
            ("GET", r"^/clinics$", self._list_clinics),
            ("POST", r"^/providers$", self._create_provider),
            ("GET", r"^/providers$", self._list_providers),
            ("GET", r"^/providers/(?P<id>[^/]+)/slots$", self._slots),
            ("POST", r"^/appointments$", self._book),
            ("GET", r"^/appointments$", self._list_appointments),
            ("POST", r"^/appointments/(?P<id>[^/]+)/cancel$", self._cancel),
            ("POST", r"^/appointments/(?P<id>[^/]+)/check-in$", self._check_in),
            ("POST", r"^/appointments/(?P<id>[^/]+)/complete$", self._complete),
            ("POST", r"^/appointments/(?P<id>[^/]+)/reschedule$", self._reschedule),
            ("POST", r"^/waitlist$", self._join_waitlist),
            ("POST", r"^/invoices/(?P<id>[^/]+)/pay$", self._pay_invoice),
            ("GET", r"^/search$", self._search),
            ("POST", r"^/intake$", self._intake),
            ("POST", r"^/insurance/estimate$", self._insurance_estimate),
            ("GET", r"^/reports/summary$", self._stats),
            ("GET", r"^/reports/daily$", self._daily),
        ]

    def handle(self, method, path, payload=None, query=None):
        payload = payload or {}
        query = query or {}
        # Allow query strings embedded in the path.
        if "?" in path:
            path, _, raw = path.partition("?")
            for pair in raw.split("&"):
                if "=" in pair:
                    key, value = pair.split("=", 1)
                    query.setdefault(key, value)
        for route_method, pattern, handler in self.routes:
            if route_method != method.upper():
                continue
            match = re.match(pattern, path)
            if match:
                try:
                    status, body = handler(payload, query, **match.groupdict())
                    return status, body
                except NotFoundError as exc:
                    return 404, {"error": str(exc), "code": exc.code}
                except (ConflictError, StateError) as exc:
                    return 409, {"error": str(exc), "code": exc.code}
                except ValidationError as exc:
                    return 400, {"error": str(exc), "code": exc.code}
                except PlatformError as exc:
                    return 400, {"error": str(exc), "code": exc.code}
        return 404, {"error": f"no route for {method} {path}", "code": "no_route"}

    # -- handlers ---------------------------------------------------------
    def _health(self, payload, query):
        return 200, {"status": "ok", "service": "healthcare-appointment-platform"}

    def _stats(self, payload, query):
        return 200, self.platform.reporting.summary()

    def _create_patient(self, payload, query):
        record = self.platform.patients.register(
            payload.get("name"), payload.get("email"),
            phone=payload.get("phone", ""), age=payload.get("age", 0),
            blood_type=payload.get("blood_type", ""),
            allergies=payload.get("allergies"), conditions=payload.get("conditions"),
            insurance_plan=payload.get("insurance_plan", ""))
        return 201, record

    def _list_patients(self, payload, query):
        if query.get("q"):
            return 200, {"items": self.platform.patients.search(query["q"])}
        return 200, {"items": self.platform.patients.list()}

    def _get_patient(self, payload, query, id):
        return 200, self.platform.patients.get(id)

    def _create_clinic(self, payload, query):
        return 201, self.platform.clinics.register(
            payload.get("name"), payload.get("city"),
            address=payload.get("address", ""), rooms=payload.get("rooms", 1))

    def _list_clinics(self, payload, query):
        return 200, {"items": self.platform.clinics.list(city=query.get("city"))}

    def _create_provider(self, payload, query):
        return 201, self.platform.providers.register(
            payload.get("name"), payload.get("specialty"), payload.get("email"),
            clinic_id=payload.get("clinic_id", ""),
            fee_cents=payload.get("fee_cents", 5000),
            availability=payload.get("availability"),
            languages=payload.get("languages"), rating=payload.get("rating", 0.0))

    def _list_providers(self, payload, query):
        return 200, {"items": self.platform.providers.list(
            specialty=query.get("specialty"), clinic_id=query.get("clinic_id"))}

    def _slots(self, payload, query, id):
        date_str = query.get("date")
        if not date_str:
            raise ValidationError("date query parameter is required")
        duration = int(query.get("duration", 30))
        return 200, {"items": self.platform.scheduling.slots_for_day(id, date_str, duration)}

    def _book(self, payload, query):
        record = self.platform.appointments.book(
            payload.get("patient_id"), payload.get("provider_id"),
            payload.get("clinic_id"), payload.get("date"), payload.get("start"),
            duration_minutes=payload.get("duration_minutes", 30),
            reason=payload.get("reason", ""))
        return 201, record

    def _list_appointments(self, payload, query):
        return 200, {"items": self.platform.appointments.list(
            patient_id=query.get("patient_id"), provider_id=query.get("provider_id"),
            date_str=query.get("date"), status=query.get("status"))}

    def _cancel(self, payload, query, id):
        return 200, self.platform.appointments.cancel(id, reason=payload.get("reason", ""))

    def _check_in(self, payload, query, id):
        return 200, self.platform.appointments.check_in(id)

    def _complete(self, payload, query, id):
        return 200, self.platform.complete_visit(
            id, extra_charges=payload.get("extra_charges"))

    def _reschedule(self, payload, query, id):
        return 200, self.platform.appointments.reschedule(
            id, payload.get("date"), payload.get("start"),
            duration_minutes=payload.get("duration_minutes"))

    def _join_waitlist(self, payload, query):
        return 201, self.platform.waitlist.join(
            payload.get("patient_id"), payload.get("provider_id"),
            payload.get("date"), reason=payload.get("reason", ""),
            priority=payload.get("priority", 0))

    def _pay_invoice(self, payload, query, id):
        return 200, self.platform.billing.pay(id, payload.get("amount_cents"))

    def _search(self, payload, query):
        return 200, self.platform.search.search_all(
            query.get("q", ""), page=int(query.get("page", 1)),
            per_page=int(query.get("per_page", 20)))

    def _intake(self, payload, query):
        return 200, self.platform.intake.assess(
            payload.get("symptoms", []), age=payload.get("age", 0),
            pain_level=payload.get("pain_level", 0))

    def _insurance_estimate(self, payload, query):
        return 200, self.platform.insurance.estimate(
            payload.get("plan", "none"), payload.get("charge_cents", 0),
            deductible_met_cents=payload.get("deductible_met_cents", 0))

    def _daily(self, payload, query):
        date_str = query.get("date")
        if not date_str:
            raise ValidationError("date query parameter is required")
        return 200, {"items": self.platform.reporting.daily_schedule(
            date_str, clinic_id=query.get("clinic_id"))}
