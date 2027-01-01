import io
from html import escape

import pymupdf


def make_pdf(*pages: str, password: str | None = None) -> bytes:
    document = pymupdf.open()
    for text in pages:
        document.new_page().insert_text((72, 72), text)
    if password is None:
        return document.tobytes()
    return document.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password
    )


def make_image_only_pdf() -> bytes:
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 50, 50))
    pixmap.clear_with(200)
    document = pymupdf.open()
    page = document.new_page()
    page.insert_image(page.rect, pixmap=pixmap)
    return document.tobytes()


def make_resume_pdf(name: str, sections: dict[str, list[str]]) -> bytes:
    """Lay out a resume with headings and bullet lists, as a word processor would."""
    lists = "".join(
        f"<h2>{escape(heading)}</h2><ul>"
        + "".join(f"<li>{escape(item)}</li>" for item in items)
        + "</ul>"
        for heading, items in sections.items()
    )
    story = pymupdf.Story(f"<h1>{escape(name)}</h1>{lists}")
    page = pymupdf.paper_rect("a4")
    output = io.BytesIO()
    writer = pymupdf.DocumentWriter(output)
    has_more = True
    while has_more:
        device = writer.begin_page(page)
        has_more, _ = story.place(page + (50, 50, -50, -50))
        story.draw(device)
        writer.end_page()
    writer.close()
    return output.getvalue()
