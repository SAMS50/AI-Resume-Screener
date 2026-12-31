import pytest

from rolefit.llm.privacy import PLACEHOLDER, find_name_terms, remove_personal_details


@pytest.mark.parametrize(
    "detail",
    [
        "asha.example@mail.example.co.in",
        "+91 98765 43210",
        "(555) 010-4567",
        "https://example.com/asha",
        "www.example.com",
        "linkedin.com/in/asha",
    ],
)
def test_contact_details_are_removed(detail):
    text = remove_personal_details(f"Contact: {detail} for Python work")

    assert text == f"Contact: {PLACEHOLDER} for Python work"


@pytest.mark.parametrize(
    "text",
    ["Jan 2019 - Dec 2023", "01/2019 - 12/2023", "Python 3.12, 10,000 users", "CI/CD"],
)
def test_other_numbers_are_kept(text):
    assert remove_personal_details(text) == text


def test_name_is_removed_in_full_and_in_parts():
    terms = find_name_terms("Asha Example\nPython developer", "Python developer")

    text = remove_personal_details("Asha Example. Asha built tools.", terms)

    assert text == f"{PLACEHOLDER}. {PLACEHOLDER} built tools."


def test_job_title_on_the_first_line_does_not_blank_out_its_words():
    job = "We need a backend developer."

    assert find_name_terms("Backend Developer\nPython", job) == ["Backend Developer"]


@pytest.mark.parametrize(
    "resume",
    ["Python developer with SQL.", "Python Developer", "Resume", "", "Born 1990"],
)
def test_other_first_lines_are_not_names(resume):
    assert find_name_terms(resume, "Python") == []


def test_names_with_particles_are_recognized():
    assert find_name_terms("Maria de Souza\nPython", "Python")[0] == "Maria de Souza"
