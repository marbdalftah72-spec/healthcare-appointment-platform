"""Patient registry: registration, profile updates, search."""
from .errors import ConflictError, NotFoundError, ValidationError
from .models import Patient
from .utils import new_id, now_iso
from .validation import require_nonempty, validate_age, validate_email, validate_phone

BLOOD_TYPES = {"A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", ""}


class PatientRegistry:
    def __init__(self, store, audit):
        self.store = store
        self.audit = audit

    def register(self, name, email, phone="", age=0, blood_type="",
                 allergies=None, conditions=None, insurance_plan="", actor="system"):
        email = validate_email(email)
        if any(p["email"] == email and p["active"] for p in self.store.all("patients")):
            raise ConflictError(f"patient already registered: {email}")
        if blood_type not in BLOOD_TYPES:
            raise ValidationError(f"unknown blood type: {blood_type}")
        patient = Patient(
            id=new_id("pat"), name=require_nonempty(name, "name"), email=email,
            phone=validate_phone(phone) if phone else "",
            age=validate_age(age), blood_type=blood_type,
            allergies=list(allergies or []), conditions=list(conditions or []),
            insurance_plan=insurance_plan, created_at=now_iso(),
        )
        record = self.store.put("patients", patient.to_dict())
        self.audit.record(actor, "patient.register", "patient", patient.id)
        return record

    def get(self, patient_id):
        record = self.store.get("patients", patient_id)
        if not record:
            raise NotFoundError(f"patient not found: {patient_id}")
        return record

    def update(self, patient_id, actor="system", **changes):
        record = dict(self.get(patient_id))
        allowed = {"name", "phone", "age", "blood_type", "allergies",
                   "conditions", "insurance_plan"}
        for key, value in changes.items():
            if key not in allowed:
                raise ValidationError(f"cannot update field: {key}")
            record[key] = value
        if "age" in changes:
            record["age"] = validate_age(changes["age"])
        if "phone" in changes and changes["phone"]:
            record["phone"] = validate_phone(changes["phone"])
        self.store.put("patients", record)
        self.audit.record(actor, "patient.update", "patient", patient_id)
        return record

    def deactivate(self, patient_id, actor="system"):
        record = dict(self.get(patient_id))
        record["active"] = False
        self.store.put("patients", record)
        self.audit.record(actor, "patient.deactivate", "patient", patient_id)
        return record

    def list(self, active_only=True):
        rows = self.store.all("patients")
        if active_only:
            rows = [r for r in rows if r["active"]]
        return sorted(rows, key=lambda r: r["name"].lower())

    def search(self, query):
        needle = query.strip().lower()
        if not needle:
            return self.list()
        return [r for r in self.list(active_only=False)
                if needle in r["name"].lower() or needle in r["email"]
                or needle in " ".join(r["conditions"]).lower()]

    def add_allergy(self, patient_id, allergy, actor="system"):
        record = self.get(patient_id)
        allergies = list(record["allergies"])
        allergy = require_nonempty(allergy, "allergy")
        if allergy not in allergies:
            allergies.append(allergy)
        return self.update(patient_id, actor=actor, allergies=allergies)
