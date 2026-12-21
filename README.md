# Healthcare Appointment Platform

A dependency-free healthcare appointment system written in pure
Python (standard library only). It models the operational core of a clinic
network: patients, care providers, facilities, scheduling with conflict
detection, waitlists, billing, insurance estimation, symptom intake,
notifications, audit trails, reporting, and search — exposed through a
Python API, an API-like request dispatcher, and a command line interface.

No third-party packages are required. Python 3.9+ is enough.

## Highlights

- **Registries** for patients, providers (with weekly availability windows,
  specialties, languages, fees, ratings), and clinics (opening hours, rooms).
- **Scheduling engine** that generates free slots, finds the next available
  slot for a provider, and searches across providers by specialty.
- **Appointment lifecycle**: book → check in → complete, plus cancel,
  reschedule, and no-show, all guarded by a strict state machine.
- **Conflict detection** for both provider double-booking and patient
  double-booking, with half-open interval semantics so back-to-back visits
  are allowed.
- **Waitlist** with priority ordering and automatic promotion when an
  appointment is cancelled.
- **Billing** with itemised invoices in integer cents, partial payments,
  refunds, voids, and outstanding-balance tracking.
- **Insurance estimation**: copay, deductible, and coinsurance split for
  built-in and custom plans.
- **Symptom intake scoring** that suggests urgency and visit length
  (a scheduling aid, never a diagnosis; emergencies are routed to urgent
  care guidance).
- **Notifications** queue, **append-only audit trail**, **reporting**
  (volumes, utilisation, revenue, no-show rate, busiest days), and
  **cross-entity search** with pagination.
- **Persistence** to a single JSON file with atomic writes.
- **API-like dispatcher** (`Api.handle(method, path, payload)`) that returns
  HTTP-style status codes and JSON-ready bodies, mountable behind any web
  framework.
- **CLI** for seeding demo data, booking, schedules, slots, search, intake,
  and statistics.

## Project layout

```
project10-healthcare-appointment-platform/
├── README.md
├── LICENSE
├── pyproject.toml
├── docs/
│   ├── architecture.md
│   ├── api.md
│   └── data-model.md
├── examples/
│   └── demo.py
├── src/
│   └── healthcare_platform/
│       ├── __init__.py        # public exports
│       ├── __main__.py        # python -m healthcare_platform
│       ├── errors.py          # typed error hierarchy
│       ├── validation.py      # input validation rules
│       ├── utils.py           # ids, time arithmetic, pagination
│       ├── models.py          # dataclass domain models
│       ├── store.py           # JSON persistence (atomic)
│       ├── audit.py           # append-only audit trail
│       ├── patients.py        # patient registry
│       ├── providers.py       # provider registry + availability
│       ├── clinics.py         # facility registry
│       ├── scheduling.py      # slot generation / availability search
│       ├── appointments.py    # appointment lifecycle
│       ├── waitlist.py        # waitlist + promotion
│       ├── billing.py         # invoices and payments
│       ├── insurance.py       # coverage estimation
│       ├── intake.py          # symptom urgency scoring
│       ├── notifications.py   # notification queue
│       ├── reporting.py       # operational reports
│       ├── search.py          # cross-entity search
│       ├── service.py         # HealthcarePlatform facade
│       ├── api.py             # API-like dispatcher
│       └── cli.py             # command line interface
└── tests/
    ├── support.py
    ├── test_registries.py
    ├── test_appointments.py
    ├── test_billing_insurance_intake.py
    └── test_platform_api_cli.py
```

## Quick start

```bash
cd healthcare-appointment-platform

# Run the end-to-end demo (in memory)
PYTHONPATH=src python3 -m healthcare_platform demo

# Seed a JSON database and inspect it
PYTHONPATH=src python3 -m healthcare_platform --db data.json seed
PYTHONPATH=src python3 -m healthcare_platform --db data.json stats
PYTHONPATH=src python3 -m healthcare_platform --db data.json schedule 2030-01-07

# Run the example script
PYTHONPATH=src python3 examples/demo.py

# Run the test suite
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Python API

```python
from healthcare_platform import HealthcarePlatform

platform = HealthcarePlatform()                 # or HealthcarePlatform("data.json")
clinic = platform.clinics.register("Central Clinic", "Cairo", rooms=8)
provider = platform.providers.register(
    "Dr. Layla Hassan", "cardiology", "layla@example.com", clinic["id"],
    fee_cents=15000, languages=["arabic", "english"], rating=4.9)
patient = platform.patients.register(
    "Omar Adel", "omar@example.com", age=34, insurance_plan="standard")

slots = platform.scheduling.slots_for_day(provider["id"], "2030-01-07", 30)
appointment = platform.appointments.book(
    patient["id"], provider["id"], clinic["id"],
    "2030-01-07", "10:00", reason="chest follow-up")

visit = platform.complete_visit(
    appointment["id"],
    extra_charges=[{"label": "ECG", "amount_cents": 3000}])
platform.billing.pay(visit["invoice"]["id"], visit["invoice"]["total_cents"])

estimate = platform.insurance.estimate("standard", visit["invoice"]["total_cents"])
print(platform.reporting.summary())
platform.save("data.json")
```

## API-like interface

```python
from healthcare_platform import Api, HealthcarePlatform

api = Api(HealthcarePlatform())
status, body = api.handle("GET", "/health")
status, patient = api.handle("POST", "/patients",
                             {"name": "Mona Samy", "email": "mona@example.com"})
status, slots = api.handle("GET", f"/providers/{provider_id}/slots?date=2030-01-07")
```

See [docs/api.md](docs/api.md) for the full route table.

## Design principles

- **Validation first**: every public entry point validates its inputs and
  raises typed errors (`ValidationError`, `NotFoundError`, `ConflictError`,
  `StateError`) instead of failing silently.
- **Money in integer cents**: no floating-point currency anywhere.
- **Half-open time intervals**: a 10:00–10:30 visit and a 10:30–11:00 visit
  do not conflict.
- **State machines, not flags**: appointment and invoice transitions are
  explicitly whitelisted.
- **Audit everything**: every mutation appends an audit entry with actor,
  action, entity, and timestamp.
- **Deterministic tests**: the system clock (`today`) is injectable, so
  booking-in-the-past rules are testable without mocking the system clock.

## Testing

The suite covers registries, validation, booking conflicts, lifecycle
transitions, scheduling, waitlists, billing, insurance math, intake scoring,
reporting, search, persistence round-trips, the API dispatcher, and the CLI.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Documentation

- [Architecture](docs/architecture.md) — subsystems and how they interact.
- [API reference](docs/api.md) — routes, payloads, and status codes.
- [Data model](docs/data-model.md) — entities, fields, and state machines.

## Author

Ammar Abdel Fattah (عمار عبد الفتاح) — AI Engineer

## License

MIT — see [LICENSE](LICENSE).


---

## 🖼️ Project Snapshot

![Healthcare Appointment Platform cover](https://capsule-render.vercel.app/api?type=waving&color=0:11998e,100:38ef7d&height=160&section=header&text=Healthcare%20Appointment%20Platform&fontSize=36&fontColor=ffffff&animation=fadeIn)

![Healthcare Appointment Platform repository card](https://github-readme-stats.vercel.app/api/pin/?username=marbdalftah72-spec&repo=healthcare-appointment-platform&theme=tokyonight&hide_border=true)

[🌐 Portfolio](https://marbdalftah72-spec.github.io/portfolio/) · [🐙 GitHub Profile](https://github.com/marbdalftah72-spec)
