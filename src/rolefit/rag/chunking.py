import hashlib
import re
from collections.abc import Iterator

MAX_CHUNK_LENGTH = 300
MAX_HEADING_LENGTH = 40

BULLET = r"[•●▪◦‣*–-]\s"
# PDF text rarely keeps blank lines, so bullets also start a new passage.
PASSAGE_BREAK = re.compile(rf"\n\s*\n\s*|\n\s*(?={BULLET})")
SECTION_HEADING = re.compile(
    r"^[ \t]*((?:work |professional )?experience|employment|internships?|(?:personal )?"
    r"projects?|(?:technical )?skills|education|certificat(?:es|ions)|summary)[ \t]*:?"
    r"[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
# Preferred places to cut a long passage, best first.
CUT_POINTS = [re.compile(r"[.!?]\s+"), re.compile(r"\n"), re.compile(r"\s+")]


def chunk_text(text: str) -> list[str]:
    """Split a text into unique passages, each copied verbatim from it."""
    chunks: dict[str, str] = {}
    for passage in _split_passages(text.replace("\r\n", "\n").strip()):
        for chunk in _split_long(passage):
            chunks.setdefault(_fingerprint(chunk), chunk)
    return list(chunks.values())


def find_section(text: str, chunk: str) -> str | None:
    """Return the heading above a passage, because chunks can lose theirs."""
    text = text.replace("\r\n", "\n")
    # A chunk can start with its own heading.
    end = text.find(chunk) + len(chunk.split("\n", 1)[0])
    headings = SECTION_HEADING.findall(text[:end])
    return headings[-1].capitalize() if headings else None


def _split_passages(text: str) -> Iterator[str]:
    start = 0
    for separator in PASSAGE_BREAK.finditer(text):
        passage = text[start : separator.start()]
        # A heading says little alone, so it stays with the passage that follows.
        if _is_heading(passage):
            continue
        yield passage
        start = separator.end()
    if start < len(text):
        yield text[start:]


def _is_heading(passage: str) -> bool:
    return (
        len(passage) <= MAX_HEADING_LENGTH
        and "\n" not in passage
        and not passage.endswith((".", "!", "?"))
        and not re.match(BULLET, passage)
    )


def _split_long(passage: str) -> Iterator[str]:
    while len(passage) > MAX_CHUNK_LENGTH:
        cut = _find_cut(passage[:MAX_CHUNK_LENGTH])
        yield passage[:cut].strip()
        passage = passage[cut:].strip()
    if passage:
        yield passage


def _find_cut(window: str) -> int:
    for pattern in CUT_POINTS:
        ends = [match.end() for match in pattern.finditer(window)]
        if ends and ends[-1] >= MAX_CHUNK_LENGTH // 2:
            return ends[-1]
    return MAX_CHUNK_LENGTH


def _fingerprint(chunk: str) -> str:
    normalized = " ".join(chunk.casefold().split())
    return hashlib.sha256(normalized.encode()).hexdigest()
