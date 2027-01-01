import re

from rolefit.services.skills import extract_skills

PLACEHOLDER = "[removed]"

CONTACT_DETAILS = re.compile(
    r"""
    [\w.+-]+@[\w-]+(?:\.[\w-]+)+                         # email address
    | (?:https?://|www\.)\S+                             # link
    | \b(?:linkedin|github|gitlab)\.com/\S+              # profile without a scheme
    | (?<![\w.])\+?\(?\d(?:[\s().-]{0,2}\d){8,14}(?!\w)  # phone number
    """,
    re.IGNORECASE | re.VERBOSE,
)
NAME_LINE = re.compile(r"[^\W\d_][\w.'’-]*(?:[ \t]+[^\W\d_][\w.'’-]*){1,3}")
NAME_PARTICLES = {"al", "bin", "da", "de", "del", "der", "di", "la", "van", "von"}


def find_name_terms(resume_text: str, job_description: str) -> list[str]:
    """Return the candidate's likely name and its parts, longest first.

    Most resumes start with the name. If the first line shares words with the job
    description it may be a job title, so only the full line is returned.
    """
    first_line = resume_text.strip().split("\n", 1)[0].strip()
    if not _looks_like_name(first_line):
        return []
    parts = [part for part in first_line.split() if len(part) >= 3]
    job_words = set(re.findall(r"\w+", job_description.casefold()))
    if job_words.intersection(map(str.casefold, parts)):
        return [first_line]
    return [first_line, *sorted(parts, key=len, reverse=True)]


def _looks_like_name(line: str) -> bool:
    return (
        NAME_LINE.fullmatch(line) is not None
        and all(word[0].isupper() or word in NAME_PARTICLES for word in line.split())
        and not extract_skills(line)
    )


def has_personal_details(text: str, name_terms: list[str] | None = None) -> bool:
    return remove_personal_details(text, name_terms) != text


def remove_personal_details(text: str, name_terms: list[str] | None = None) -> str:
    text = CONTACT_DETAILS.sub(PLACEHOLDER, text)
    for term in name_terms or []:
        text = re.sub(rf"(?<!\w){re.escape(term)}(?!\w)", PLACEHOLDER, text)
    return text
