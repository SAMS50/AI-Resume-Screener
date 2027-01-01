import json

from rolefit.llm.provider import LLMRequest
from rolefit.llm.schemas import FeedbackDraft
from rolefit.services.scoring import ScreeningResult

INSTRUCTIONS = """\
You give feedback on a keyword comparison between a resume and a job description.

The input is JSON with skill names and rounded percentages. matched_skills appear in \
both texts. missing_skills appear only in the job description. You have not seen \
either text, so you know nothing else about the person or the job.

Return:
- overview: one or two sentences on what this particular combination of matched and \
missing skills suggests about the fit, such as which area is covered and which is not.
- strengths: up to three comments on matched skills. Group skills that are used \
together and say why the combination is useful.
- suggestions: up to three comments on missing skills, most useful first. Give one \
concrete way to learn or show them, building on the matched skills where possible.

Rules:
- Copy the names in skills exactly from the input.
- Never mention a technology that is not in the input.
- Address the reader as "you". Write plain, specific sentences.
- A matched skill is only mentioned in the resume. Do not claim experience, \
proficiency, seniority, years, projects or results.
- A missing skill may still be known, so say that the resume does not mention it.
- Do not repeat the percentages, and do not say whether to hire, reject or interview \
anyone.
- Return an empty list when there are no skills for it."""


def build_payload(result: ScreeningResult) -> dict:
    """Return everything the provider receives about a screening.

    The free tier forbids personal and confidential information. Skill names come
    from our own vocabulary, never from the submitted text, and percentages are
    rounded because exact ones could help to recognize a text.
    """
    return {
        "matched_skills": result.matched_skills,
        "missing_skills": result.missing_skills,
        "match_score_percent": _round_to_ten(result.match_score),
        "text_similarity_percent": _round_to_ten(100 * result.text_similarity),
    }


def build_request(result: ScreeningResult) -> LLMRequest:
    return LLMRequest(
        instructions=INSTRUCTIONS,
        data=json.dumps(build_payload(result)),
        response_schema=FeedbackDraft.model_json_schema(),
    )


def _round_to_ten(percent: float) -> int:
    return 10 * round(percent / 10)
