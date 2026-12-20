"""Domain models as dataclasses with dict round-tripping."""
from dataclasses import asdict, dataclass, field

APPOINTMENT_STATUSES = {"scheduled", "checked_in", "completed", "cancelled", "no_show"}
INVOICE_STATUSES = {"unpaid", "partial", "paid", "refunded", "void"}
ACTIVE_APPOINTMENT_STATUSES = {"scheduled", "checked_in"}


@dataclass
class Patient:
    id: str
    name: str
    email: str
    phone: str = ""
    age: int = 0
    blood_type: str = ""
    allergies: list = field(default_factory=list)
    conditions: list = field(default_factory=list)
    insurance_plan: str = ""
    active: bool = True
    created_at: str = ""

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})


@dataclass
class Provider:
    id: str
    name: str
    specialty: str
    email: str
    clinic_id: str = ""
    fee_cents: int = 5000
    # weekday ("0"=Mon .. "6"=Sun) -> list of [start, end] windows
    availability: dict = field(default_factory=dict)
    languages: list = field(default_factory=list)
    rating: float = 0.0
    active: bool = True
    created_at: str = ""

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})


@dataclass
class Clinic:
    id: str
    name: str
    city: str
    address: str = ""
    phone: str = ""
    rooms: int = 1
    open_time: str = "08:00"
    close_time: str = "20:00"
    active: bool = True
    created_at: str = ""

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})


@dataclass
class Appointment:
    id: str
    patient_id: str
    provider_id: str
    clinic_id: str
    date: str
    start: str
    end: str
    reason: str = ""
    status: str = "scheduled"
    notes: str = ""
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})


@dataclass
class Invoice:
    id: str
    appointment_id: str
    patient_id: str
    items: list = field(default_factory=list)  # {label, amount_cents}
    paid_cents: int = 0
    status: str = "unpaid"
    created_at: str = ""

    @property
    def total_cents(self):
        return sum(item["amount_cents"] for item in self.items)

    @property
    def balance_cents(self):
        return self.total_cents - self.paid_cents

    def to_dict(self):
        data = asdict(self)
        data["total_cents"] = self.total_cents
        data["balance_cents"] = self.balance_cents
        return data

    @classmethod
    def from_dict(cls, data):
        clean = {k: data[k] for k in cls.__dataclass_fields__ if k in data}
        return cls(**clean)


@dataclass
class Notification:
    id: str
    recipient_id: str
    channel: str
    subject: str
    body: str
    read: bool = False
    created_at: str = ""

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})


@dataclass
class WaitlistEntry:
    id: str
    patient_id: str
    provider_id: str
    date: str
    reason: str = ""
    priority: int = 0
    status: str = "waiting"  # waiting | promoted | removed
    created_at: str = ""

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})


@dataclass
class AuditEntry:
    id: str
    actor: str
    action: str
    entity: str
    entity_id: str
    detail: str = ""
    created_at: str = ""

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})
