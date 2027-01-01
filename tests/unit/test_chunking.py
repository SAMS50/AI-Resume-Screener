import pytest

from rolefit.example import SAMPLE_RESUME
from rolefit.rag.chunking import MAX_CHUNK_LENGTH, chunk_text, find_section


def test_splits_at_blank_lines_and_keeps_lines_of_a_paragraph_together():
    text = "First line.\nSecond line.\n\n  \nNext paragraph."

    assert chunk_text(text) == ["First line.\nSecond line.", "Next paragraph."]


def test_bullets_become_separate_passages():
    text = "Work history at Example Ltd.\n• Built APIs\n• Wrote tests"

    assert chunk_text(text) == [
        "Work history at Example Ltd.",
        "• Built APIs",
        "• Wrote tests",
    ]


def test_headings_stay_with_the_passage_below():
    assert chunk_text("Projects\n\nBuilt a parser.\n\nEducation") == [
        "Projects\n\nBuilt a parser.",
        "Education",
    ]


def test_repeated_passages_are_kept_once_despite_case_and_spacing():
    text = "Built a parser.\n\nWrote tests.\n\nbuilt  a\nPARSER."

    assert chunk_text(text) == ["Built a parser.", "Wrote tests."]


def test_long_paragraphs_are_cut_between_sentences():
    sentence = "Maintained the booking service for hotel partners. "

    chunks = chunk_text("".join(f"{n} {sentence}" for n in range(20)))

    assert len(chunks) > 1
    assert all(chunk.endswith("partners.") for chunk in chunks)


@pytest.mark.parametrize(
    "text",
    [SAMPLE_RESUME, "word " * 500, "x" * 1000, "a\nb\n" * 300],
    ids=["sample", "no-sentences", "no-spaces", "short-lines"],
)
def test_passages_are_short_and_copied_from_the_text(text):
    chunks = chunk_text(text)

    assert chunks
    assert all(0 < len(chunk) <= MAX_CHUNK_LENGTH for chunk in chunks)
    assert all(chunk in text for chunk in chunks)


def test_windows_line_endings_are_handled():
    assert chunk_text("First part.\r\n\r\nSecond part.") == [
        "First part.",
        "Second part.",
    ]


@pytest.mark.parametrize("text", ["", " \n\n "])
def test_blank_text_has_no_passages(text):
    assert chunk_text(text) == []


def test_passages_keep_their_section():
    resume = (
        "Asha Example\r\n\r\nWORK EXPERIENCE\r\nIntern\r\n- Built APIs\r\n- Wrote tests"
        "\r\n\r\nProjects:\r\nBook tracker"
    )

    sections = {chunk: find_section(resume, chunk) for chunk in chunk_text(resume)}

    assert sections["- Wrote tests"] == "Work experience"
    assert sections["Projects:\nBook tracker"] == "Projects"
    assert find_section("Asha Example", "Asha Example") is None
