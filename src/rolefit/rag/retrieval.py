from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from rolefit.rag.chunking import chunk_text
from rolefit.services.skills import extract_skills

MIN_RELEVANCE = 0.05
# These values were chosen on the labelled cases in tests/data/retrieval_cases.json.
SKILL_TERM_REPEATS = 2
WORD_PREFIX_LENGTH = 5

_split_words = TfidfVectorizer(stop_words="english").build_analyzer()


@dataclass(frozen=True)
class Evidence:
    text: str
    relevance: float
    matched_skills: list[str]


def find_evidence(
    resume_text: str, job_description: str, top_k: int = 3
) -> list[Evidence]:
    """Return the resume passages most similar to the job description."""
    chunks = chunk_text(resume_text)
    vectorizer = TfidfVectorizer(analyzer=_split_terms, sublinear_tf=True)
    try:
        chunk_vectors = vectorizer.fit_transform(chunks)
    except ValueError:
        # Raised when the resume contains nothing but stop words or punctuation.
        return []
    scores = cosine_similarity(vectorizer.transform([job_description]), chunk_vectors)
    ranked = sorted(zip(scores[0], chunks, strict=True), key=lambda pair: -pair[0])

    job_skills = extract_skills(job_description)
    return [
        Evidence(
            text=chunk,
            relevance=min(float(score), 1.0),
            matched_skills=sorted(extract_skills(chunk) & job_skills, key=str.lower),
        )
        for score, chunk in ranked[:top_k]
        if score >= MIN_RELEVANCE
    ]


def _split_terms(text: str) -> list[str]:
    # Shortened words let "crash" match "crashes". Canonical skill names let "K8s"
    # match "Kubernetes" and keep names such as C++.
    words = [word[:WORD_PREFIX_LENGTH] for word in _split_words(text)]
    skill_terms = [f"skill:{name}" for name in extract_skills(text)]
    return words + skill_terms * SKILL_TERM_REPEATS
