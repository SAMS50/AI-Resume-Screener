import io

import pytest

from rolefit.core.exceptions import (
    InputTooLargeError,
    InvalidInputError,
    UnsupportedFileError,
)
from rolefit.core.limits import MAX_PDF_BYTES, MAX_TEXT_LENGTH
from rolefit.services.resume_input import read_resume, validate_text
from tests.pdf_files import make_pdf


def test_reads_text_or_pdf():
    assert read_resume("Python developer", None) == "Python developer"
    assert read_resume("  ", io.BytesIO(make_pdf("Python developer"))) == (
        "Python developer"
    )


@pytest.mark.parametrize(
    ("text", "pdf", "error"),
    [
        ("Python developer", b"%PDF-", InvalidInputError),
        ("", None, InvalidInputError),
        ("", b"plain text", UnsupportedFileError),
        ("", b"%PDF-" + b"0" * MAX_PDF_BYTES, InputTooLargeError),
    ],
    ids=["both", "neither", "not-pdf", "too-large"],
)
def test_rejects_unusable_input(text, pdf, error):
    with pytest.raises(error):
        read_resume(text, io.BytesIO(pdf) if pdf else None)


def test_text_length_limit_is_inclusive():
    validate_text("resume", "a" * MAX_TEXT_LENGTH)
    with pytest.raises(InputTooLargeError):
        validate_text("resume", "a" * (MAX_TEXT_LENGTH + 1))
