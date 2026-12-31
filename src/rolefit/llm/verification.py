"""Checks model output against its sources. Anything that fails is dropped.

The checks compare words, not meaning, so they can reject a fair paraphrase and can
miss a claim that reuses the quoted words in a different sense.
"""

import re

from rolefit.llm.privacy import PLACEHOLDER
from rolefit.llm.schemas import StrengthDraft
from rolefit.services.skills import SKILL_REGEX, extract_skills

WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)?")
SENTENCE_END = re.compile(r"[.!?]\s")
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
    return _words(sentence) & HEDGES <= claim_words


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


def _words(text: str) -> set[str]:
    return {_base_form(word) for word in WORD.findall(_tidy(text).casefold())}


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
    return word.removesuffix("e") if len(word) > 3 else word


# Words that carry no fact about the candidate.
FRAMING_WORDS = _words(
    "a an and also as at by candidate describe for from has have in include into is it "
    "its list mention of on or resume show skill state that the their they this to was "
    "were which with"
)
# Leaving one of these out would turn a claim into a stronger one.
HEDGES = _words(
    "no not never without lack neither nor cannot don't doesn't didn't haven't hasn't "
    "learn interest basic beginner aspire plan want hope eager familiar exposure "
    "assist help shadow"
)
VERDICTS = _words(
    "hire recommend reject shortlist ideal perfect exceptional outstanding"
)
