import pytest

from rolefit.services.parser import PdfError, extract_pdf_text, is_pdf
from tests.pdf_files import make_image_only_pdf, make_pdf


def test_extracts_text_from_every_page_and_keeps_line_breaks():
    text = extract_pdf_text(make_pdf("Asha Example\nPython developer", "Uses Docker"))

    assert [line.strip() for line in text.splitlines() if line.strip()] == [
        "Asha Example",
        "Python developer",
        "Uses Docker",
    ]


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"%PDF-1.7 this is not really a PDF", "damaged"),
        (make_pdf("Secret", password="pw"), "password-protected"),
        (make_pdf(""), "No text was found"),
        (make_image_only_pdf(), "image-only"),
    ],
    ids=["corrupt", "encrypted", "blank", "image-only"],
)
def test_unusable_pdfs_raise_a_clear_error(data, message):
    with pytest.raises(PdfError, match=message):
        extract_pdf_text(data)


def test_recognizes_pdf_by_content():
    assert is_pdf(make_pdf("Hello"))
    assert not is_pdf(b"plain text pretending to be a resume")
    assert not is_pdf(b"")
