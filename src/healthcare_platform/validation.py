"""Input validation helpers. Every public entry point validates first."""
import re
from datetime import date, time

from .errors import ValidationError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-()]{6,19}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^\d{2}:\d{2}$")

SPECIALTIES = {
    "general", "cardiology", "dermatology", "pediatrics", "orthopedics",
    "neurology", "ophthalmology", "dentistry", "psychiatry", "radiology",
    "gynecology", "urology", "oncology", "physiotherapy", "nutrition",
}


def require_nonempty(value, field):
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValidationError(f"{field} is required")
    return value.strip() if isinstance(value, str) else value


def validate_email(value, field="email"):
    value = require_nonempty(value, field)
    if not EMAIL_RE.match(value):
        raise ValidationError(f"{field} is not a valid email address")
    return value.lower()


def validate_phone(value, field="phone"):
    value = require_nonempty(value, field)
    if not PHONE_RE.match(value):
        raise ValidationError(f"{field} is not a valid phone number")
    return value


def validate_date(value, field="date"):
    value = require_nonempty(value, field)
    if not DATE_RE.match(value):
        raise ValidationError(f"{field} must be YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValidationError(f"{field} is not a real calendar date")


def validate_time(value, field="time"):
    value = require_nonempty(value, field)
    if not TIME_RE.match(value):
        raise ValidationError(f"{field} must be HH:MM")
    hour, minute = (int(part) for part in value.split(":"))
    if hour > 23 or minute > 59:
        raise ValidationError(f"{field} is out of range")
    return time(hour, minute)


def validate_duration(value, field="duration_minutes"):
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError(f"{field} must be an integer")
    if value < 5 or value > 480:
        raise ValidationError(f"{field} must be between 5 and 480")
    if value % 5 != 0:
        raise ValidationError(f"{field} must be a multiple of 5")
    return value


def validate_money_cents(value, field="amount_cents", allow_zero=False):
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError(f"{field} must be integer cents")
    if value < 0 or (value == 0 and not allow_zero):
        raise ValidationError(f"{field} must be positive")
    return value


def validate_percent(value, field="percent"):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValidationError(f"{field} must be a number")
    if value < 0 or value > 100:
        raise ValidationError(f"{field} must be between 0 and 100")
    return float(value)


def validate_specialty(value):
    value = require_nonempty(value, "specialty").lower()
    if value not in SPECIALTIES:
        raise ValidationError(f"unknown specialty: {value}")
    return value


def validate_age(value):
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError("age must be an integer")
    if value < 0 or value > 130:
        raise ValidationError("age must be between 0 and 130")
    return value


def validate_choice(value, choices, field):
    if value not in choices:
        raise ValidationError(f"{field} must be one of {sorted(choices)}")
    return value
