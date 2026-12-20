"""Healthcare Appointment Platform.

A dependency-free (Python standard library only) platform for clinics:
patients, care providers, scheduling with conflict detection, waitlists,
billing, insurance estimation, symptom intake, notifications, audit
trails, reporting, search, a CLI, and an API-like dispatcher.
"""
from .api import Api
from .errors import (ConflictError, NotFoundError, PlatformError, StateError,
                     ValidationError)
from .service import HealthcarePlatform

__version__ = "1.0.0"
__all__ = [
    "Api", "HealthcarePlatform", "PlatformError", "ValidationError",
    "NotFoundError", "ConflictError", "StateError", "__version__",
]
