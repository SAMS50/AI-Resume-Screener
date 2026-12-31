from app.services.scoring import ScreeningResult

STRONG_MATCH = 70
PARTIAL_MATCH = 40
MAX_LISTED_SKILLS = 5


def summarize(result: ScreeningResult) -> str:
    score = f"{result.match_score:g}%"

    if result.scoring_mode == "text_similarity_only":
        return (
            f"The resume scores {score} based on wording alone. "
            "No known skills were recognized in the job description, so skills "
            "could not be compared and the score should be read with caution."
        )

    sentences = [
        f"The resume shows {_describe_match(result.match_score)} "
        f"for this job description, with a score of {score}."
    ]
    if result.matched_skills:
        sentences.append(f"It mentions {_join_skills(result.matched_skills)}.")
    else:
        sentences.append("None of the recognized job skills were detected.")

    if not result.missing_skills:
        sentences.append("All recognized job skills were detected.")
    elif result.matched_skills:
        sentences.append(
            f"Not detected in the resume: {_join_skills(result.missing_skills)}."
        )
    else:
        sentences.append(f"The job asks for {_join_skills(result.missing_skills)}.")
    return " ".join(sentences)


def _describe_match(score: float) -> str:
    if score >= STRONG_MATCH:
        return "a strong match"
    if score >= PARTIAL_MATCH:
        return "a partial match"
    return "a weak match"


def _join_skills(skills: list[str]) -> str:
    listed = skills[:MAX_LISTED_SKILLS]
    remaining = len(skills) - len(listed)
    if remaining:
        listed = [*listed, f"{remaining} more"]
    if len(listed) == 1:
        return listed[0]
    return f"{', '.join(listed[:-1])} and {listed[-1]}"
