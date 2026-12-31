class AppError(Exception):
    """An expected failure. The message is safe to show to the user."""

    status_code = 400
    headers: dict[str, str] | None = None


class InvalidInputError(AppError):
    status_code = 422


class InputTooLargeError(AppError):
    status_code = 413


class UnsupportedFileError(AppError):
    status_code = 415


class AuthenticationError(AppError):
    status_code = 401


class PermissionDeniedError(AppError):
    status_code = 403


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    status_code = 409


class TooManyAttemptsError(AppError):
    status_code = 429

    def __init__(self, message: str, retry_after: int) -> None:
        super().__init__(message)
        self.headers = {"Retry-After": str(retry_after)}


class ServiceUnavailableError(AppError):
    status_code = 503
