"""Shared test fixtures."""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from healthcare_platform import HealthcarePlatform  # noqa: E402

MONDAY = "2030-01-07"
TUESDAY = "2030-01-08"
SATURDAY = "2030-01-12"


def make_platform():
    """Platform with one clinic, two providers, three patients."""
    platform = HealthcarePlatform(today=date(2030, 1, 1))
    clinic = platform.clinics.register("Central Clinic", "Cairo", rooms=6)
    layla = platform.providers.register(
        "Dr. Layla Hassan", "cardiology", "layla@example.com", clinic["id"],
        fee_cents=15000, languages=["arabic", "english"], rating=4.9)
    karim = platform.providers.register(
        "Dr. Karim Nasser", "general", "karim@example.com", clinic["id"],
        fee_cents=8000, rating=4.7)
    omar = platform.patients.register("Omar Adel", "omar@example.com", age=34,
                                      insurance_plan="standard")
    mona = platform.patients.register("Mona Samy", "mona@example.com", age=28,
                                      insurance_plan="premium")
    youssef = platform.patients.register("Youssef Ali", "youssef@example.com", age=7)
    return {
        "platform": platform, "clinic": clinic, "layla": layla,
        "karim": karim, "omar": omar, "mona": mona, "youssef": youssef,
    }


def book_default(ctx, patient="omar", provider="layla", start="10:00",
                 date_str=MONDAY, duration=30, reason="checkup"):
    platform = ctx["platform"]
    return platform.appointments.book(
        ctx[patient]["id"], ctx[provider]["id"], ctx["clinic"]["id"],
        date_str, start, duration_minutes=duration, reason=reason)
