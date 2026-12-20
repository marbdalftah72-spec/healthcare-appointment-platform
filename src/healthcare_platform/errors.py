"""Typed errors for the Healthcare Appointment Platform."""


class PlatformError(Exception):
    """Base class for all platform errors."""

    code = "platform_error"


class ValidationError(PlatformError):
    code = "validation_error"


class NotFoundError(PlatformError):
    code = "not_found"


class ConflictError(PlatformError):
    code = "conflict"


class StateError(PlatformError):
    code = "invalid_state"


class PermissionDeniedError(PlatformError):
    code = "permission_denied"
