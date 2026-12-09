import pytest

from app.rag.chunking import chunk_pages
from app.rag.extraction import PageText
from app.rag.tokens import count_tokens


def _sentences(n: int, prefix: str = "S") -> str:
    return " ".join(f"{prefix}{i} employees accrue leave every month of service." for i in range(n))


def test_short_text_is_one_chunk():
    chunks = chunk_pages([PageText("One short policy.", None)], 100, 20)
    assert len(chunks) == 1
    assert chunks[0].content == "One short policy."
    assert chunks[0].metadata == {}


def test_empty_input_gives_no_chunks():
    assert chunk_pages([PageText("   \n\n ", 1)], 100, 20) == []


def test_chunks_respect_size_and_cover_all_text():
    text = _sentences(120)
    chunks = chunk_pages([PageText(text, 1)], 120, 30)
    assert len(chunks) > 3
    assert all(c.token_count <= 120 + 5 for c in chunks)  # small slack for join spaces
    joined = " ".join(c.content for c in chunks)
    for i in range(120):
        assert f"S{i} " in joined
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_consecutive_chunks_overlap():
    chunks = chunk_pages([PageText(_sentences(60), None)], 100, 30)
    for prev, cur in zip(chunks, chunks[1:], strict=False):
        last_sentence = prev.content.split(". ")[-1].rstrip(".")
        assert last_sentence in cur.content


def test_zero_overlap_has_no_repetition():
    chunks = chunk_pages([PageText(_sentences(60), None)], 100, 0)
    joined = " ".join(c.content for c in chunks)
    assert joined.count("S10 ") == 1


def test_oversized_sentence_is_split_by_tokens():
    huge = "word " * 1000
    chunks = chunk_pages([PageText(huge, None)], 200, 20)
    assert len(chunks) >= 5
    assert all(count_tokens(c.content) <= 205 for c in chunks)


def test_page_ranges_recorded():
    pages = [PageText(_sentences(15, "A"), 1), PageText(_sentences(15, "B"), 2)]
    chunks = chunk_pages(pages, 150, 0)
    assert chunks[0].metadata["page_start"] == 1
    assert chunks[-1].metadata["page_end"] == 2
    spanning = [c for c in chunks if c.metadata["page_start"] != c.metadata["page_end"]]
    assert all("A" in c.content and "B" in c.content for c in spanning)


def test_paragraph_breaks_preserved():
    text = "First paragraph here.\n\nSecond paragraph here."
    assert chunk_pages([PageText(text, None)], 100, 10)[0].content == text


def test_invalid_overlap():
    with pytest.raises(ValueError):
        chunk_pages([PageText("x", None)], 100, 100)
