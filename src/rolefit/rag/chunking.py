import re
from collections.abc import Iterator
from dataclasses import dataclass

MAX_CHUNK_LENGTH = 300
MAX_HEADING_LENGTH = 40

BULLET = re.compile(r"(?:[•●▪◦‣·■□➢✓*–\x00\ue000-\uf8ff\ufffd-]|o|\d{1,2}[.)])(?=\s|$)")
SENTENCE_END = re.compile(r"[.!?][\"'”’)]?$")
CUT_POINTS = [re.compile(r"[.!?]\s+"), re.compile(r"\n"), re.compile(r"\s+")]

QUALIFIER = (
    r"(?:academic|additional|career|core|employment|key|personal|professional|project"
    r"|relevant|selected|technical|volunteer|work)\s+"
)
TOPIC = (
    r"(?:about\s+me|achievements|awards|background|certificat(?:es|ions)|competencies"
    r"|coursework|education|employment|experience|expertise|history|hobbies|interests"
    r"|internships?|languages|objective|profile|projects?|publications|qualifications"
    r"|skills|summary|technologies|tools|training|volunteering)"
)
SECTION_HEADING = re.compile(
    rf"(?:{QUALIFIER})*{TOPIC}"
    rf"(?:(?:\s*[&/,]\s*|\s+(?:and|of)\s+|\s+)(?:{QUALIFIER})*{TOPIC})*\s*:?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Chunk:
    text: str
    section: str | None


def chunk_text(text: str) -> list[Chunk]:
    """Split a text into unique passages, each copied verbatim from one section."""
    chunks: dict[str, Chunk] = {}
    for passage, section in _split_passages(text.replace("\r\n", "\n")):
        for part in _split_long(passage):
            key = " ".join(part.casefold().split())
            chunks.setdefault(key, Chunk(part, section))
    return list(chunks.values())


def _split_passages(text: str) -> Iterator[tuple[str, str | None]]:
    section = None
    lines: list[str] = []
    start = end = position = 0
    after_blank = True

    for line in text.split("\n"):
        line_start, position = position, position + len(line) + 1
        content = line.strip()
        if not content:
            after_blank = True
            continue

        is_heading = _is_section_heading(content, after_blank)
        if lines and (is_heading or _starts_passage(content, lines, after_blank)):
            yield text[start:end].strip(), section
            lines = []
        if is_heading:
            section = " ".join(content.rstrip(" :").split()).capitalize()
        if not lines:
            start = line_start
        lines.append(content)
        end = line_start + len(line)
        after_blank = False

    if lines:
        yield text[start:end].strip(), section


def _is_section_heading(line: str, after_blank: bool) -> bool:
    return (
        len(line) <= MAX_HEADING_LENGTH
        and (after_blank or not line[0].islower())
        and SECTION_HEADING.fullmatch(line) is not None
    )


def _starts_passage(line: str, previous: list[str], after_blank: bool) -> bool:
    if len(previous) == 1 and _introduces_next_line(previous[0]):
        return False
    return (
        after_blank
        or BULLET.match(line) is not None
        or SENTENCE_END.search(previous[-1]) is not None
    )


def _introduces_next_line(line: str) -> bool:
    if BULLET.match(line):
        return BULLET.fullmatch(line) is not None
    return len(line) <= MAX_HEADING_LENGTH and not SENTENCE_END.search(line)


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
