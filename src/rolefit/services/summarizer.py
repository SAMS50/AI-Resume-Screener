from rolefit.services.scoring import ScreeningResult

STRONG_MATCH = 70
PARTIAL_MATCH = 40
MAX_LISTED_SKILLS = 5


def summarize(result: ScreeningResult) -> str:
    if result.scoring_mode == "text_similarity_only":
        return _summarize_wording(result.match_score)
    if not result.matched_skills:
        return (
            "The resume shows none of the skills recognized in the job description. "
            f"The role mentions {_join_skills(result.missing_skills, 'and')}, "
            "so there is little evidence of a fit."
        )
    return _summarize_skills(result)


def _summarize_skills(result: ScreeningResult) -> str:
    matched = _join_skills(result.matched_skills, "and")
    if not result.missing_skills:
        return (
            "The resume aligns closely with this role. It mentions every skill "
            f"recognized in the job description: {matched}."
        )

    if result.match_score >= STRONG_MATCH:
        missing = _join_skills(result.missing_skills, "and")
        return (
            f"The resume aligns closely with this role, showing {matched}. "
            f"The job description also mentions {missing}, which the resume does not."
        )

    missing = _join_skills(result.missing_skills, "or")
    if result.match_score >= PARTIAL_MATCH:
        return (
            f"The resume shows relevant skills for this role, including {matched}. "
            f"However, it gives no evidence of {missing}, which makes it a partial "
            "match."
        )
    return (
        "The resume has limited overlap with this role. "
        f"It mentions {matched}, but gives no evidence of {missing}."
    )


def _summarize_wording(score: float) -> str:
    if score >= STRONG_MATCH:
        overlap = "is very similar to"
    elif score >= PARTIAL_MATCH:
        overlap = "partly overlaps with"
    else:
        overlap = "has little in common with"
    return (
        "No known skills were recognized in the job description, so skills could not "
        f"be compared. The resume's wording {overlap} the job description, which is "
        "only a rough sign of fit."
    )


def _join_skills(skills: list[str], conjunction: str) -> str:
    listed = skills[:MAX_LISTED_SKILLS]
    remaining = len(skills) - len(listed)
    if remaining:
        noun = "skill" if remaining == 1 else "skills"
        listed = [*listed, f"{remaining} other {noun}"]
    if len(listed) == 1:
        return listed[0]
    return f"{', '.join(listed[:-1])} {conjunction} {listed[-1]}"
