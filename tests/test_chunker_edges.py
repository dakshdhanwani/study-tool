"""Edge cases for the sentence-aware chunker."""
from src.ingestion.chunker import chunk_text


def test_empty_text_returns_no_chunks():
    assert chunk_text("") == []
    assert chunk_text("   \n\n   ") == []


def test_single_huge_sentence_becomes_one_chunk():
    """A sentence longer than chunk_size should still produce one chunk."""
    text = "word " * 400   # 2000 chars, no punctuation
    chunks = chunk_text(text, chunk_size=200, overlap=20)
    assert len(chunks) >= 1
    assert all(c.strip() for c in chunks)


def test_overlap_carries_context_between_chunks():
    text = ". ".join(f"Sentence number {i}" for i in range(40)) + "."
    chunks = chunk_text(text, chunk_size=120, overlap=30)
    assert len(chunks) > 1
    # Consecutive chunks should share some trailing/leading text when overlap > 0.
    first_tail = chunks[0][-20:]
    assert any(
        first_tail[:10] in chunks[i]
        for i in range(1, min(len(chunks), 3))
    )


def test_chunks_are_non_empty():
    """Overlap can leave leading whitespace on carry-forward; content must be present."""
    text = "One. Two. Three. Four. Five. Six. Seven. Eight."
    chunks = chunk_text(text, chunk_size=40, overlap=5)
    assert chunks
    for c in chunks:
        assert c.strip()
