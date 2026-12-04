"""Edge cases for the citation parser."""
from src.generation.citation_parser import (
    parse_citations, is_refusal, get_refusal_reason, extract_answer_and_citations,
)


def test_slide_style_page_label():
    """Pages can be strings like 'slide-3', not just numbers."""
    citations = parse_citations("See [slides_01.pdf:slide-3] for details.")
    assert len(citations) == 1
    assert citations[0].page_number == "slide-3"


def test_empty_text_returns_no_citations():
    assert parse_citations("") == []
    assert parse_citations("No citations here at all.") == []


def test_malformed_brackets_are_ignored():
    """Nested or unclosed brackets must not crash the parser."""
    text = "A [lecture.pdf:5] [unclosed B] [notes.md:2]"
    cites = parse_citations(text)
    srcs = {c.source_file for c in cites}
    assert "lecture.pdf" in srcs
    assert "notes.md" in srcs
    assert "unclosed B" not in srcs  # no colon → not a citation


def test_refusal_reason_extraction():
    reason = get_refusal_reason("NOT_IN_MATERIALS: concept not covered in corpus")
    assert reason == "concept not covered in corpus"
    assert get_refusal_reason("A normal answer.") == ""


def test_extract_answer_strips_whitespace():
    answer, _, is_ref = extract_answer_and_citations("   hello world  ")
    assert answer == "hello world"
    assert is_ref is False


def test_is_refusal_whitespace_tolerant():
    assert is_refusal("   NOT_IN_MATERIALS: whatever")
    assert not is_refusal("Note: NOT_IN_MATERIALS appears mid-sentence.")
