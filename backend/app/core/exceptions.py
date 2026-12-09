"""Domain errors raised by services and mapped to HTTP responses in main.py.

Services stay free of FastAPI imports; routes stay free of error-mapping logic.
"""


class AppError(Exception):
    status_code = 400
    detail = "Bad request"

    def __init__(self, detail: str | None = None):
        super().__init__(detail or self.detail)
        self.detail = detail or self.detail


class NotFoundError(AppError):
    status_code = 404
    detail = "Resource not found"


class ConflictError(AppError):
    status_code = 409
    detail = "Resource already exists"


class AuthenticationError(AppError):
    status_code = 401
    detail = "Could not validate credentials"


class PermissionDeniedError(AppError):
    status_code = 403
    detail = "Not allowed"


class ServiceUnavailableError(AppError):
    status_code = 503
    detail = "A required service is unavailable"


class TooManyRequestsError(AppError):
    status_code = 429
    detail = "Too many attempts"

    def __init__(self, detail: str | None = None, retry_after: int = 60):
        super().__init__(detail)
        self.retry_after = retry_after
