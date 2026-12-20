# Data Model

All entities are stored as JSON-compatible dicts keyed by `id`. IDs are
prefixed by entity (`pat-`, `prv-`, `cln-`, `apt-`, `inv-`, `ntf-`, `wtl-`,
`aud-`) followed by a counter and a short random suffix.

## Patient

| Field | Type | Notes |
|---|---|---|
| `id`, `name`, `email` | string | Email unique among active patients, stored lower-case. |
| `phone` | string | Optional, format-validated. |
| `age` | int | 0–130. |
| `blood_type` | string | One of `A+ A- B+ B- AB+ AB- O+ O-` or empty. |
| `allergies`, `conditions` | list[string] | Free-form clinical notes. |
| `insurance_plan` | string | Plan name understood by the insurance service. |
| `active`, `created_at` | bool, string | Soft-delete flag and ISO timestamp. |

## Provider

| Field | Type | Notes |
|---|---|---|
| `name`, `email` | string | |
| `specialty` | string | One of the validated specialty set (cardiology, general, pediatrics, …). |
| `clinic_id` | string | Home facility; must exist if given. |
| `fee_cents` | int | Consultation fee in integer cents. |
| `availability` | dict | Weekday `"0"` (Mon) – `"6"` (Sun) → list of `[start, end]` windows. Default Mon–Fri 09:00–17:00. |
| `languages` | list[string] | Searchable. |
| `rating` | float | Clamped to 0–5; lists sort by rating descending. |
| `active`, `created_at` | bool, string | |

## Clinic

`name`, `city`, `address`, `phone`, `rooms` (positive int),
`open_time` / `close_time` (`HH:MM`, close after open), `active`,
`created_at`. Appointments must fall inside opening hours.

## Appointment

| Field | Notes |
|---|---|
| `patient_id`, `provider_id`, `clinic_id` | Foreign keys, all must exist and be active at booking time. |
| `date` | `YYYY-MM-DD`, not in the past (unless `allow_past`). |
| `start`, `end` | `HH:MM`; `end = start + duration` (5–480 min, multiple of 5). |
| `reason`, `notes` | Booking reason and post-visit notes. |
| `status` | See state machine below. |
| `created_at`, `updated_at` | ISO timestamps. |

### Appointment state machine

```
scheduled ──► checked_in ──► completed
    │             │
    ├─────────────┴──► cancelled
    └────────────────► no_show        (also from checked_in)
```

Only `scheduled` appointments can be rescheduled. Cancelled and no-show
appointments free their slot immediately.

## Invoice

| Field | Notes |
|---|---|
| `appointment_id`, `patient_id` | |
| `items` | List of `{label, amount_cents}`. |
| `paid_cents` | Cumulative payments. |
| `total_cents`, `balance_cents` | Derived on read, never stored. |
| `status` | `unpaid → partial → paid`, plus `refunded` and `void`. Overpayment is rejected; voiding requires zero payments. |

## Waitlist entry

`patient_id`, `provider_id`, `date`, `reason`, `priority` (higher first,
then earliest created), `status`: `waiting → promoted | removed`.
A patient may wait only once per provider per day.

## Notification

`recipient_id`, `channel` (`in_app`, `email`, `sms`, `push`), `subject`,
`body`, `read`, `created_at`. Booking, cancellation, rescheduling, and
waitlist promotion enqueue notifications automatically.

## Audit entry

`actor`, `action` (e.g. `appointment.book`), `entity`, `entity_id`,
`detail`, `created_at`. Append-only; every mutating service call records
one entry.

## Insurance plans

Built-in plans: `basic` (50% after a 500.00 deductible, 25.00 copay),
`standard` (80%, 250.00, 15.00), `premium` (95%, no deductible, 5.00),
`none`. Estimation order: copay first, then remaining deductible, then the
coverage percentage on the rest. `insurer_pays + patient_pays` always equals
the charge.
