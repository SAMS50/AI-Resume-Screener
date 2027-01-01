import pytest

from rolefit.example import SAMPLE_RESUME
from rolefit.rag.chunking import MAX_CHUNK_LENGTH, chunk_text


def split(text: str) -> list[str]:
    return [chunk.text for chunk in chunk_text(text)]


def test_splits_at_blank_lines_and_keeps_wrapped_lines_together():
    text = "A sentence that\nwraps.\n\n  \nNext paragraph."

    assert split(text) == ["A sentence that\nwraps.", "Next paragraph."]


def test_a_line_that_ends_a_sentence_ends_the_passage():
    assert split("Built APIs.\nWrote tests\nin Pytest.") == [
        "Built APIs.",
        "Wrote tests\nin Pytest.",
    ]


def test_bullets_become_separate_passages():
    text = "Work history at Example Ltd.\n• Built APIs\n• Wrote tests"

    assert split(text) == [
        "Work history at Example Ltd.",
        "• Built APIs",
        "• Wrote tests",
    ]


def test_headings_stay_with_the_passage_below():
    assert split("Projects\n\nBuilt a parser.\n\nEducation") == [
        "Projects\n\nBuilt a parser.",
        "Education",
    ]


def test_repeated_passages_are_kept_once_despite_case_and_spacing():
    text = "Built a parser.\n\nWrote tests.\n\nbuilt  a\nPARSER."

    assert split(text) == ["Built a parser.", "Wrote tests."]


def test_long_paragraphs_are_cut_between_sentences():
    sentence = "Maintained the booking service for hotel partners. "

    chunks = split("".join(f"{n} {sentence}" for n in range(20)))

    assert len(chunks) > 1
    assert all(chunk.endswith("partners.") for chunk in chunks)


@pytest.mark.parametrize(
    "text",
    [SAMPLE_RESUME, "word " * 500, "x" * 1000, "a\nb\n" * 300],
    ids=["sample", "no-sentences", "no-spaces", "short-lines"],
)
def test_passages_are_short_and_copied_from_the_text(text):
    chunks = split(text)

    assert chunks
    assert all(0 < len(chunk) <= MAX_CHUNK_LENGTH for chunk in chunks)
    assert all(chunk in text for chunk in chunks)


def test_windows_line_endings_are_handled():
    assert split("First part.\r\n\r\nSecond part.") == [
        "First part.",
        "Second part.",
    ]


@pytest.mark.parametrize("text", ["", " \n\n "])
def test_blank_text_has_no_passages(text):
    assert split(text) == []


def test_passages_keep_their_section():
    resume = (
        "Asha Example\r\n\r\nWORK EXPERIENCE\r\nIntern\r\n- Built APIs\r\n- Wrote tests"
        "\r\n\r\nProjects:\r\nBook tracker"
    )

    sections = {chunk.text: chunk.section for chunk in chunk_text(resume)}

    assert sections == {
        "Asha Example": None,
        "WORK EXPERIENCE\nIntern": "Work experience",
        "- Built APIs": "Work experience",
        "- Wrote tests": "Work experience",
        "Projects:\nBook tracker": "Projects",
    }


def test_a_phrase_repeated_elsewhere_does_not_change_the_section():
    resume = "Skills\n\nPython and SQL.\n\nProjects\n\nA tracker.\n\nPython"

    assert chunk_text(resume)[-1].text == "Python"
    assert chunk_text(resume)[-1].section == "Projects"


@pytest.mark.parametrize(
    "heading",
    [
        "Experience",
        "WORK HISTORY",
        "Professional Experience:",
        "Employment History",
        "Career Summary",
        "Summary of Qualifications",
        "Key Skills",
        "Technical Expertise",
        "Skills & Tools",
        "Academic Projects",
        "Academic Background",
        "Education and Training",
        "Certifications",
        "Awards",
        "Hobbies & Interests",
        "About Me",
    ],
)
def test_common_headings_start_a_section_without_blank_lines(heading):
    before, after = chunk_text(f"Asha Example\n{heading}\nBuilt a parser")

    assert before.section is None
    assert after.text == f"{heading}\nBuilt a parser"
    assert after.section == heading.rstrip(":").capitalize()


@pytest.mark.parametrize(
    "line",
    [
        "Project Management",
        "Experience with Python",
        "Training new staff",
        "Languages: English",
        "experience",
        "- Projects",
    ],
)
def test_other_lines_are_not_headings(line):
    assert {chunk.section for chunk in chunk_text(f"Five years of\n{line}")} == {None}


@pytest.mark.parametrize("sign", ["•", "-", "·", "➢", "\uf0b7", "\x00", "o", "1."])
def test_bullet_signs_of_common_editors_are_recognized(sign):
    text = f"Worked at Example Ltd.\n{sign} Built APIs\n{sign} Wrote tests"

    assert split(text)[1:] == [f"{sign} Built APIs", f"{sign} Wrote tests"]


def test_a_bullet_on_its_own_line_stays_with_its_text():
    assert split("•\nBuilt APIs\n•\nWrote tests") == ["•\nBuilt APIs", "•\nWrote tests"]


def test_sections_are_never_mixed():
    resume = "Skills\nPython\nEducation\nExample University\nProjects\nTracker"

    assert split(resume) == [
        "Skills\nPython",
        "Education\nExample University",
        "Projects\nTracker",
    ]
