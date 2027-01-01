"""Checks model output against its sources. Anything that fails is dropped.

The checks compare words, not meaning, so they can reject a fair paraphrase and can
miss a claim that reuses the quoted words in a different sense.
"""

import re

from rolefit.llm.privacy import PLACEHOLDER
from rolefit.llm.schemas import StrengthDraft
from rolefit.services.skills import SKILL_REGEX, extract_skills

WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)?")
NUMBER = re.compile(r"\d+")
VERDICT_PATTERN = re.compile(
    r"\b(?:hir(?:e|ing)|reject\w*|shortlist\w*|experts?|seniority|perfect|ideal)\b",
    re.IGNORECASE,
)
SENTENCE_END = re.compile(r"[.!?]\s")
NEGATIONS = set(
    "no not never lack lacks lacking lacked neither nor cannot unable unfamiliar "
    "inexperienced novice".split()
)
# "Without downtime" is an achievement, "without experience" is not.
MISSING_EXPERIENCE = re.compile(
    r"\b(?:without|little|limited|minimal)\s+(?:[\w-]+\s+){0,2}"
    r"(?:experience|exposure|knowledge|training|skills?|background)\b"
    r"|\bnew\s+to\b",
    re.IGNORECASE,
)
ONGOING_LEARNING = re.compile(
    r"\bLearning\b"
    r"|(?i:\b(?:currently|now|still|started|enjoy|love|am|is|been)\s+(?:learning|studying)\b)"
    r"|\blearning\s+(?:to|how|about|through)\b"
    r"|(?i:\b(?:interested\s+in|interest\s+in|aspiring|aspires?\s+to|eager\s+to|keen\s+to"
    r"|(?:want|hope|plan|look)(?:s|ing|ning)?\s+to)\b)"
)
IRREGULAR_FORMS = {
    "built": "build",
    "led": "lead",
    "ran": "run",
    "taught": "teach",
    "used": "use",
    "using": "use",
    "written": "write",
    "wrote": "write",
}


def is_supported(strength: StrengthDraft, passage: str) -> bool:
    passage, quote = _tidy(passage), _tidy(strength.quote)
    position = _find_phrase(passage, quote)
    if position is None or PLACEHOLDER in quote:
        return False
    if not extract_skills(strength.claim) <= extract_skills(quote):
        return False

    claim_words = _words(strength.claim)
    facts = claim_words - FRAMING_WORDS - _skill_words(strength.claim)
    if claim_words & VERDICTS or not facts <= _words(quote):
        return False
    # A quote can leave out the "no" or "learning" next to it, so the whole sentence
    # is checked.
    sentence = _sentence_around(passage, position, position + len(quote))
    if _denies_or_postpones(sentence):
        return False
    return _words(sentence) & QUALIFIERS <= claim_words


def has_verdict(text: str) -> bool:
    return VERDICT_PATTERN.search(text) is not None


def is_plausible_comment(text: str, sources: str) -> bool:
    """Check free text, which gives an opinion and so has no quote.

    It may only name skills and numbers found in the sources, and no verdicts.
    """
    # In lower case, terms such as "data analysis" are ordinary words.
    named_skills = {
        skill
        for match in SKILL_REGEX.finditer(text)
        if not match[0].islower()
        for skill in extract_skills(match[0])
    }
    return (
        named_skills <= extract_skills(sources)
        and set(NUMBER.findall(text)) <= set(NUMBER.findall(sources))
        and not has_verdict(text)
    )


def is_unmet_requirement(
    requirement: str, job_description: str, resume_text: str
) -> bool:
    requirement = _tidy(requirement)
    words = _words(requirement) - FRAMING_WORDS
    return (
        bool(words)
        and PLACEHOLDER not in requirement
        and _find_phrase(_tidy(job_description), requirement) is not None
        and not extract_skills(requirement) & extract_skills(resume_text)
        and not words <= _words(resume_text)
    )


def _denies_or_postpones(sentence: str) -> bool:
    """Tell whether a sentence states a lack of experience or a plan to gain it."""
    words = _raw_words(sentence.replace("not only", ""))
    if words & NEGATIONS or any(word.endswith("n't") for word in words):
        return True
    if MISSING_EXPERIENCE.search(sentence):
        return True
    # Names such as "Machine Learning" are skills, not signs of a learner.
    if ONGOING_LEARNING.search(SKILL_REGEX.sub("", sentence)):
        return True
    return any(
        SKILL_REGEX.match(sentence, match.end())
        for match in re.finditer(r"\blearning\s+", sentence)
    )


def _tidy(text: str) -> str:
    return " ".join(text.replace("’", "'").split())


def _find_phrase(text: str, phrase: str) -> int | None:
    match = re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text)
    return match.start() if match else None


def _sentence_around(text: str, start: int, end: int) -> str:
    breaks = [match.end() for match in SENTENCE_END.finditer(text)]
    first = max((position for position in breaks if position <= start), default=0)
    last = min((position for position in breaks if position >= end), default=len(text))
    return text[first:last]


def _skill_words(text: str) -> set[str]:
    return {word for match in SKILL_REGEX.finditer(text) for word in _words(match[0])}


def _raw_words(text: str) -> set[str]:
    return set(WORD.findall(_tidy(text).casefold()))


def _words(text: str) -> set[str]:
    return {_base_form(word) for word in _raw_words(text)}


def _base_form(word: str) -> str:
    """Reduce common inflections, so that "managed" equals "managing"."""
    if len(word) <= 3:
        return IRREGULAR_FORMS.get(word, word)
    word = IRREGULAR_FORMS.get(word, word)
    if not word.endswith("ss"):
        for suffix, replacement in (("ies", "y"), ("ing", ""), ("ed", ""), ("s", "")):
            stem = word.removesuffix(suffix)
            if stem != word and len(stem) >= 3:
                word = stem + replacement
                break
    if word[-1] == word[-2] and word[-1] not in "lsz":
        word = word[:-1]
    # "Note" must not become "not".
    if len(word) > 3 and word[:-1] not in NEGATIONS:
        word = word.removesuffix("e")
    return word


# Words that carry no fact about the candidate.
FRAMING_WORDS = _words(
    "a across an and also as at both by candidate describe for from has have in "
    "include into is it its list mention of on or resume show skill state that the "
    "their they this through to was were which while with you your"
)
# A claim has to keep these words, or it would overstate its quote.
QUALIFIERS = _words("without assist help shadow familiar exposure basic beginner")
VERDICTS = _words(
    "hire recommend reject shortlist ideal perfect exceptional outstanding"
)
