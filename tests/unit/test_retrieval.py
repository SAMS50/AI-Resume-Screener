from rolefit.rag.retrieval import find_evidence

RESUME = """\
Migrated services to K8s and wrote runbooks.

Fixed crashes reported by users.

Coached a youth football team."""


def test_skill_aliases_and_word_forms_match():
    (by_alias,) = find_evidence(RESUME, "Kubernetes")
    (by_form,) = find_evidence(RESUME, "Crash fixing")

    assert by_alias.text == "Migrated services to K8s and wrote runbooks."
    assert by_alias.matched_skills == ["Kubernetes"]
    assert by_form.text == "Fixed crashes reported by users."
    assert by_form.matched_skills == []


def test_returns_the_best_passages_first_up_to_the_limit():
    job = "Kubernetes services, crashes, football team"

    evidence = find_evidence(RESUME, job, top_k=2)

    assert len(evidence) == 2
    assert evidence[0].relevance >= evidence[1].relevance
    assert all(0 < item.relevance <= 1 for item in evidence)


def test_unrelated_or_empty_resumes_give_no_evidence():
    assert find_evidence(RESUME, "Florist for wedding bouquets") == []
    assert find_evidence("and the of", "Python developer") == []
    assert find_evidence("", "Python developer") == []


def test_repeating_a_keyword_does_not_beat_a_passage_covering_more():
    resume = "Python Python Python Python.\n\nPython services with Docker on AWS."

    best = find_evidence(resume, "Python, Docker and AWS")[0]

    assert best.text == "Python services with Docker on AWS."
