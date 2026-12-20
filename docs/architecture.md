# Architecture

The platform is a layered, dependency-free Python package. Each subsystem is
a small service class with a single responsibility; the
`HealthcarePlatform` facade wires them together and is the only object most
callers need.

## Layers

```
CLI (cli.py)          API dispatcher (api.py)      Examples / embedders
        \                     |                           /
         -------- HealthcarePlatform facade (service.py) --------
                                |
   +----------+----------+------+------+----------+-----------+
   |          |          |             |          |           |
Patients  Providers  Clinics    Appointments  Billing   Reporting
   |          |          |        |     |        |           |
   +----------+----------+--- Scheduling  Waitlist  Insurance Intake
                                |
                    Notifications · Audit · Search
                                |
                        DataStore (store.py)
                     in-memory dicts + atomic JSON
```

## Subsystems

| Module | Responsibility |
|---|---|
| `errors.py` | Typed exception hierarchy with stable error codes. |
| `validation.py` | Email, phone, date, time, duration, money, specialty rules. |
| `utils.py` | ID generation, time arithmetic, overlap checks, pagination. |
| `models.py` | Dataclasses for every entity with dict round-tripping. |
| `store.py` | Collections (`id -> dict`) plus atomic JSON save/load. |
| `audit.py` | Append-only audit trail for every mutation. |
| `patients.py` | Patient registration, profile updates, search, allergies. |
| `providers.py` | Provider registry, weekly availability windows. |
| `clinics.py` | Facility registry, opening-hours checks. |
| `scheduling.py` | Free-slot generation and next-available search. |
| `appointments.py` | Booking, conflict detection, lifecycle state machine. |
| `waitlist.py` | Priority queue and promotion on cancellation. |
| `billing.py` | Itemised invoices, payments, refunds, voids. |
| `insurance.py` | Copay / deductible / coinsurance estimation. |
| `intake.py` | Symptom urgency scoring for scheduling guidance. |
| `notifications.py` | Notification queue with read tracking. |
| `reporting.py` | Volumes, utilisation, revenue, no-show rate. |
| `search.py` | Cross-entity search with pagination. |
| `service.py` | Facade plus composite flows (`complete_visit`, `cancel_and_promote`, `seed_demo`). |
| `api.py` | Framework-free `(method, path, payload) -> (status, body)` dispatcher. |
| `cli.py` | Argparse command line interface over a JSON database file. |

## Key decisions

- **Records are plain dicts in the store.** Dataclasses are used at the
  boundary for construction and derived fields (invoice totals), which keeps
  JSON persistence trivial and migrations painless.
- **Validation at the edge.** Services validate before mutating, so the
  store never holds an invalid record.
- **Half-open intervals.** `[start, end)` overlap logic lets back-to-back
  appointments share a boundary minute.
- **Integer cents.** All money is `*_cents` integers; formatting happens in
  `utils.format_money`.
- **Injectable clock.** `HealthcarePlatform(today=...)` accepts a date or a
  callable, making past-booking rules deterministic in tests.
- **Atomic persistence.** Saves write to a temp file in the target directory
  and `os.replace` it into place, so a crash never corrupts the database.
- **Composite flows live in the facade.** `complete_visit` (check in →
  complete → invoice) and `cancel_and_promote` (cancel → waitlist head)
  coordinate services without coupling them to each other.

## Extending

- Swap `DataStore` for a database-backed implementation with the same
  `put/get/all/remove/count` interface; no service changes needed.
- Mount `Api.handle` behind any WSGI/ASGI framework for real HTTP.
- Add delivery adapters (email/SMS/push) that drain the notification queue.
