# API Reference

The API layer is framework-free:

```python
from healthcare_platform import Api, HealthcarePlatform

api = Api(HealthcarePlatform())
status, body = api.handle("GET", "/health")
# (200, {"status": "ok", "service": "healthcare-appointment-platform"})
```

`handle(method, path, payload=None, query=None)` returns an HTTP-style
status code and a JSON-ready dict. Query strings may be embedded in the path
(`/search?q=omar`) or passed as the `query` dict.

## Routes

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness probe. |
| GET | `/stats` | Platform summary report. |
| POST | `/patients` | Register a patient. Body: `name`, `email`, optional `phone`, `age`, `blood_type`, `allergies`, `conditions`, `insurance_plan`. |
| GET | `/patients` | List patients; `?q=` searches. |
| GET | `/patients/{id}` | Fetch one patient. |
| POST | `/clinics` | Register a clinic. Body: `name`, `city`, optional `address`, `rooms`. |
| GET | `/clinics` | List clinics; `?city=` filters. |
| POST | `/providers` | Register a provider. Body: `name`, `specialty`, `email`, optional `clinic_id`, `fee_cents`, `availability`, `languages`, `rating`. |
| GET | `/providers` | List providers; `?specialty=`, `?clinic_id=` filter. |
| GET | `/providers/{id}/slots?date=YYYY-MM-DD` | Free slots; `?duration=` in minutes (default 30). |
| POST | `/appointments` | Book. Body: `patient_id`, `provider_id`, `clinic_id`, `date`, `start`, optional `duration_minutes`, `reason`. |
| GET | `/appointments` | List; `?patient_id=`, `?provider_id=`, `?date=`, `?status=` filter. |
| POST | `/appointments/{id}/cancel` | Cancel; optional `reason`. |
| POST | `/appointments/{id}/check-in` | Check the patient in. |
| POST | `/appointments/{id}/complete` | Complete the visit and create an invoice; optional `extra_charges`. |
| POST | `/appointments/{id}/reschedule` | Body: `date`, `start`, optional `duration_minutes`. |
| POST | `/waitlist` | Join a waitlist. Body: `patient_id`, `provider_id`, `date`, optional `reason`, `priority`. |
| POST | `/invoices/{id}/pay` | Pay an invoice. Body: `amount_cents`. |
| GET | `/search?q=...` | Cross-entity search; `?page=`, `?per_page=`. |
| POST | `/intake` | Symptom assessment. Body: `symptoms` (list), optional `age`, `pain_level`. |
| POST | `/insurance/estimate` | Coverage split. Body: `plan`, `charge_cents`, optional `deductible_met_cents`. |
| GET | `/reports/summary` | Same as `/stats`. |
| GET | `/reports/daily?date=YYYY-MM-DD` | Daily schedule with names resolved. |

## Status codes

| Code | Meaning |
|---|---|
| 200 | Success. |
| 201 | Resource created. |
| 400 | Validation error (`code: "validation_error"`). |
| 404 | Not found, or no such route (`code: "no_route"`). |
| 409 | Conflict or invalid state transition. |

Error bodies look like:

```json
{"error": "provider already booked at that time", "code": "conflict"}
```

## CLI

```
python -m healthcare_platform [--db FILE] <command>

Commands:
  seed                     create the demo dataset
  demo                     run an in-memory end-to-end demo
  stats                    print the platform summary as JSON
  patients | providers | clinics
  schedule DATE            daily schedule
  slots PROVIDER_ID DATE [--duration N]
  add-patient NAME EMAIL [--age N]
  book PATIENT PROVIDER CLINIC DATE START [--duration N] [--reason TEXT]
  cancel APPOINTMENT_ID    cancel and promote the waitlist head
  search QUERY
  intake SYMPTOMS          comma-separated, e.g. cough,headache [--pain N]
```
