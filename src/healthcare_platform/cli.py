"""Command line interface.

Examples:
    python -m healthcare_platform --db data.json seed
    python -m healthcare_platform --db data.json stats
    python -m healthcare_platform --db data.json patients
    python -m healthcare_platform --db data.json schedule 2030-01-07
    python -m healthcare_platform demo
"""
import argparse
import json
import sys

from .api import Api
from .errors import PlatformError
from .service import HealthcarePlatform


def build_parser():
    parser = argparse.ArgumentParser(
        prog="healthcare-platform",
        description="Healthcare Appointment Platform")
    parser.add_argument("--db", default=None,
                        help="JSON database file (created if missing)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("seed", help="create the demo dataset")
    sub.add_parser("demo", help="run an in-memory end-to-end demo")
    sub.add_parser("stats", help="print platform summary as JSON")
    sub.add_parser("patients", help="list patients")
    sub.add_parser("providers", help="list providers")
    sub.add_parser("clinics", help="list clinics")

    schedule = sub.add_parser("schedule", help="daily schedule for a date")
    schedule.add_argument("date")

    slots = sub.add_parser("slots", help="free slots for a provider on a date")
    slots.add_argument("provider_id")
    slots.add_argument("date")
    slots.add_argument("--duration", type=int, default=30)

    add_patient = sub.add_parser("add-patient", help="register a patient")
    add_patient.add_argument("name")
    add_patient.add_argument("email")
    add_patient.add_argument("--age", type=int, default=0)

    book = sub.add_parser("book", help="book an appointment")
    book.add_argument("patient_id")
    book.add_argument("provider_id")
    book.add_argument("clinic_id")
    book.add_argument("date")
    book.add_argument("start")
    book.add_argument("--duration", type=int, default=30)
    book.add_argument("--reason", default="")

    cancel = sub.add_parser("cancel", help="cancel an appointment")
    cancel.add_argument("appointment_id")

    search = sub.add_parser("search", help="search across entities")
    search.add_argument("query")

    intake = sub.add_parser("intake", help="assess symptoms (comma separated)")
    intake.add_argument("symptoms")
    intake.add_argument("--age", type=int, default=0)
    intake.add_argument("--pain", type=int, default=0)
    return parser


def _print(payload):
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))


def main(argv=None):
    args = build_parser().parse_args(argv)
    platform = HealthcarePlatform(path=args.db)
    try:
        if args.command == "seed":
            _print(platform.seed_demo())
        elif args.command == "demo":
            ids = platform.seed_demo()
            visit = platform.complete_visit(ids["appointments"][0])
            invoice = platform.billing.pay(
                visit["invoice"]["id"], visit["invoice"]["total_cents"])
            _print({"seeded": ids, "invoice": invoice,
                    "summary": platform.reporting.summary()})
            return 0
        elif args.command == "stats":
            _print(platform.reporting.summary())
        elif args.command == "patients":
            _print(platform.patients.list())
        elif args.command == "providers":
            _print(platform.providers.list())
        elif args.command == "clinics":
            _print(platform.clinics.list())
        elif args.command == "schedule":
            _print(platform.reporting.daily_schedule(args.date))
        elif args.command == "slots":
            _print(platform.scheduling.slots_for_day(
                args.provider_id, args.date, args.duration))
        elif args.command == "add-patient":
            _print(platform.patients.register(args.name, args.email, age=args.age))
        elif args.command == "book":
            _print(platform.appointments.book(
                args.patient_id, args.provider_id, args.clinic_id,
                args.date, args.start, duration_minutes=args.duration,
                reason=args.reason))
        elif args.command == "cancel":
            _print(platform.cancel_and_promote(args.appointment_id))
        elif args.command == "search":
            _print(platform.search.search_all(args.query))
        elif args.command == "intake":
            symptoms = [s.strip() for s in args.symptoms.split(",") if s.strip()]
            _print(platform.intake.assess(symptoms, age=args.age, pain_level=args.pain))
            return 0
    except PlatformError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.db:
        platform.save()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
