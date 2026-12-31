class AppError(Exception):
    """An expected failure. The message is safe to show to the user."""

    status_code = 400


class InvalidInputError(AppError):
    status_code = 422


class InputTooLargeError(AppError):
    status_code = 413


class UnsupportedFileError(AppError):
    status_code = 415
