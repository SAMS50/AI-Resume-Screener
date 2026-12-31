import re

import pymupdf

from rolefit.core.exceptions import InvalidInputError

PDF_SIGNATURE = b"%PDF-"

# MuPDF would otherwise print its own diagnostics about damaged files.
pymupdf.TOOLS.mupdf_display_errors(False)


class PdfError(InvalidInputError):
    """The PDF cannot be used."""


def is_pdf(data: bytes) -> bool:
    # Readers accept a few leading bytes before the signature.
    return PDF_SIGNATURE in data[:1024]


def has_usable_text(text: str) -> bool:
    return re.search(r"[^\W\d_]{2,}", text) is not None


def extract_pdf_text(data: bytes) -> str:
    try:
        with pymupdf.open(stream=data, filetype="pdf") as document:
            if document.needs_pass:
                raise PdfError(
                    "The PDF is password-protected. Upload an unlocked copy."
                )
            text = "\n".join(page.get_text() for page in document).strip()
    except (pymupdf.FileDataError, RuntimeError) as error:
        raise PdfError("The PDF is damaged and could not be read.") from error

    if not has_usable_text(text):
        raise PdfError(
            "No text was found in the PDF. Scanned or image-only resumes are not "
            "supported, so paste the text instead."
        )
    return text
