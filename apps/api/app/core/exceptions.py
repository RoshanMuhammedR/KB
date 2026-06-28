class AppError(Exception):
    """Base exception for errors we want to expose with a stable JSON shape."""

    status_code = 400
    code = "app_error"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class AuthError(AppError):
    status_code = 401
    code = "auth_error"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ProviderError(AppError):
    status_code = 502
    code = "provider_error"


class ValidationError(AppError):
    status_code = 422
    code = "validation_error"

