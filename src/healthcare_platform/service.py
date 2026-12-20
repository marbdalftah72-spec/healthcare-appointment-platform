"""Facade wiring every subsystem into one HealthcarePlatform object."""
from .appointments import AppointmentService
from .audit import AuditLog
from .billing import BillingService
from .clinics import ClinicRegistry
from .insurance import InsuranceService
from .intake import IntakeService
from .notifications import NotificationService
from .patients import PatientRegistry
from .providers import ProviderRegistry
from .reporting import ReportingService
from .scheduling import SchedulingService
from .search import SearchService
from .store import DataStore
from .waitlist import WaitlistService


class HealthcarePlatform:
    """Single entry point used by the CLI, the API layer, and embedders.

    >>> platform = HealthcarePlatform()
    >>> clinic = platform.clinics.register("Central Clinic", "Cairo")
    >>> provider = platform.providers.register(
    ...     "Dr. Layla Hassan", "cardiology", "layla@example.com", clinic["id"])
    >>> patient = platform.patients.register("Omar Adel", "omar@example.com")
    >>> appointment = platform.appointments.book(
    ...     patient["id"], provider["id"], clinic["id"],
    ...     "2030-01-07", "10:00", reason="checkup")
    >>> appointment["status"]
    'scheduled'
    """

    def __init__(self, path=None, today=None):
        self.store = DataStore(path)
        self.audit = AuditLog(self.store)
        self.notifications = NotificationService(self.store)
        self.patients = PatientRegistry(self.store, self.audit)
        self.clinics = ClinicRegistry(self.store, self.audit)
        self.providers = ProviderRegistry(self.store, self.audit)
        self.scheduling = SchedulingService(self.store, self.providers)
        self.appointments = AppointmentService(
            self.store, self.audit, self.patients, self.providers,
            self.clinics, self.notifications, today=today)
        self.waitlist = WaitlistService(
            self.store, self.audit, self.patients, self.providers,
            self.notifications)
        self.billing = BillingService(self.store, self.audit)
        self.insurance = InsuranceService()
        self.intake = IntakeService()
        self.reporting = ReportingService(self.store)
        self.search = SearchService(self.store)

    def save(self, path=None):
        return self.store.save(path)

    def load(self, path=None):
        self.store.load(path)
        return self

    def complete_visit(self, appointment_id, extra_charges=None, actor="system"):
        """Check in (if needed), complete, invoice the provider fee + extras."""
        appointment = self.appointments.get(appointment_id)
        if appointment["status"] == "scheduled":
            self.appointments.check_in(appointment_id, actor=actor)
        appointment = self.appointments.complete(appointment_id, actor=actor)
        provider = self.providers.get(appointment["provider_id"])
        items = [{"label": f"Consultation ({provider['specialty']})",
                  "amount_cents": provider["fee_cents"]}]
        items.extend(extra_charges or [])
        invoice = self.billing.create_invoice(
            appointment_id, appointment["patient_id"], items, actor=actor)
        return {"appointment": appointment, "invoice": invoice}

    def cancel_and_promote(self, appointment_id, actor="system"):
        """Cancel an appointment and promote the head of its waitlist."""
        appointment = self.appointments.cancel(appointment_id, actor=actor)
        promoted = None
        head = self.waitlist.next_in_line(appointment["provider_id"],
                                          appointment["date"])
        if head:
            promoted = self.waitlist.promote(head["id"], actor=actor)
        return {"appointment": appointment, "promoted": promoted}

    def seed_demo(self):
        """Create a small deterministic demo dataset. Returns created ids."""
        clinic = self.clinics.register(
            "Central Clinic", "Cairo", address="12 Nile Street",
            phone="+20 100 000 0000", rooms=8)
        clinic2 = self.clinics.register(
            "North Clinic", "Giza", address="4 Palm Avenue", rooms=5)
        layla = self.providers.register(
            "Dr. Layla Hassan", "cardiology", "layla@example.com",
            clinic["id"], fee_cents=15000, languages=["arabic", "english"],
            rating=4.9)
        karim = self.providers.register(
            "Dr. Karim Nasser", "general", "karim@example.com",
            clinic2["id"], fee_cents=8000, languages=["arabic"], rating=4.7)
        sara = self.providers.register(
            "Dr. Sara Adel", "pediatrics", "sara@example.com",
            clinic["id"], fee_cents=10000, languages=["arabic", "french"],
            rating=4.8)
        patients = [
            self.patients.register("Omar Adel", "omar@example.com", age=34,
                                   blood_type="O+", insurance_plan="standard"),
            self.patients.register("Mona Samy", "mona@example.com", age=28,
                                   blood_type="A+", insurance_plan="premium"),
            self.patients.register("Youssef Ali", "youssef@example.com", age=7,
                                   insurance_plan="basic"),
        ]
        appointments = [
            self.appointments.book(patients[0]["id"], layla["id"], clinic["id"],
                                   "2030-01-07", "10:00", reason="chest follow-up"),
            self.appointments.book(patients[1]["id"], karim["id"], clinic2["id"],
                                   "2030-01-07", "11:00", reason="annual checkup"),
            self.appointments.book(patients[2]["id"], sara["id"], clinic["id"],
                                   "2030-01-08", "09:30", reason="vaccination"),
        ]
        return {
            "clinics": [clinic["id"], clinic2["id"]],
            "providers": [layla["id"], karim["id"], sara["id"]],
            "patients": [p["id"] for p in patients],
            "appointments": [a["id"] for a in appointments],
        }
