from typing import BinaryIO

from rolefit.core.exceptions import (
    InputTooLargeError,
    InvalidInputError,
    UnsupportedFileError,
)
from rolefit.core.limits import MAX_PDF_BYTES, MAX_TEXT_LENGTH
from rolefit.services.parser import extract_pdf_text, has_usable_text, is_pdf


def read_resume(text: str, pdf: BinaryIO | None) -> str:
    if pdf and text.strip():
        raise InvalidInputError("Provide the resume as text or as a PDF, not both.")
    resume = _read_pdf(pdf) if pdf else text
    validate_text("resume", resume)
    return resume


def validate_text(label: str, text: str) -> None:
    if not has_usable_text(text):
        raise InvalidInputError(f"The {label} does not contain any readable text.")
    if len(text) > MAX_TEXT_LENGTH:
        raise InputTooLargeError(
            f"The {label} is longer than {MAX_TEXT_LENGTH:,} characters."
        )


def _read_pdf(pdf: BinaryIO) -> str:
    data = pdf.read(MAX_PDF_BYTES + 1)
    if len(data) > MAX_PDF_BYTES:
        raise InputTooLargeError("The PDF is larger than the 5 MB limit.")
    if not is_pdf(data):
        raise UnsupportedFileError("The uploaded file is not a PDF.")
    return extract_pdf_text(data)
