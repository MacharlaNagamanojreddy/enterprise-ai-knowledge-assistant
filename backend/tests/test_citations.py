import uuid

import pytest

from app.rag.citations import extract_citations, make_excerpt
from app.rag.retrieval import RetrievedChunk


def _src(n: int, content: str = "content", pages=(None, None)) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        document_name=f"doc{n}.pdf",
        knowledge_base_id=uuid.uuid4(),
        chunk_index=n,
        content=content,
        page_start=pages[0],
        page_end=pages[1],
        score=0.9 - n / 10,
    )


SOURCES = [_src(1, "Leave is 25 days.", (3, 3)), _src(2, "Expenses need receipts."), _src(3)]


def test_valid_markers_become_citations_in_order():
    text, cites = extract_citations("Leave is 25 days [1]. Receipts needed [2].", SOURCES)
    assert text == "Leave is 25 days [1]. Receipts needed [2]."
    assert [c.number for c in cites] == [1, 2]
    assert cites[0].document_name == "doc1.pdf"
    assert cites[0].chunk_id == SOURCES[0].chunk_id
    assert (cites[0].page_start, cites[0].page_end) == (3, 3)
    assert cites[0].excerpt == "Leave is 25 days."


@pytest.mark.parametrize(
    ("answer", "expected_text", "expected_numbers"),
    [
        ("A [1, 2].", "A [1][2].", [1, 2]),
        ("A [2][1] and [1].", "A [2][1] and [1].", [1, 2]),
        ("A [ 3 ].", "A [3].", [3]),
        ("A [1, 1].", "A [1].", [1]),
    ],
)
def test_marker_formats(answer, expected_text, expected_numbers):
    text, cites = extract_citations(answer, SOURCES)
    assert text == expected_text
    assert [c.number for c in cites] == expected_numbers


def test_invented_citation_numbers_are_removed():
    text, cites = extract_citations("Fact [7]. Other [0]. Mixed [2, 9].", SOURCES)
    assert text == "Fact. Other. Mixed [2]."
    assert [c.number for c in cites] == [2]


def test_no_markers_means_no_citations():
    text, cites = extract_citations("An answer without citations.", SOURCES)
    assert cites == [] and text == "An answer without citations."


def test_non_citation_brackets_untouched():
    text, _ = extract_citations("See section [a] and list [1].", SOURCES)
    assert text == "See section [a] and list [1]."


def test_no_sources_means_every_marker_is_invalid():
    text, cites = extract_citations("Claim [1].", [])
    assert text == "Claim." and cites == []


def test_excerpt_truncates_on_word_boundary():
    long = "word " * 200
    ex = make_excerpt(long, 50)
    assert ex.endswith("…") and len(ex) <= 51 and "  " not in ex
    assert make_excerpt("  short\n text ") == "short text"


HANDBOOK = (
    "Acme Handbook. Annual leave is 25 days per year. Up to 5 days carry over. "
    "Sick Leave. Employees are entitled to 10 days of paid sick leave per year. "
    "A doctor's certificate is needed after 3 days."
)


def test_excerpt_starts_at_the_sentence_supporting_the_claim():
    sources = [_src(1, HANDBOOK)]
    _, [cite] = extract_citations("Employees get 10 days of paid sick leave per year [1].", sources)
    assert cite.excerpt.startswith("…Employees are entitled to 10 days of paid sick leave")


def test_excerpt_from_start_when_first_sentence_is_best():
    sources = [_src(1, HANDBOOK)]
    _, [cite] = extract_citations("The Acme handbook applies [1].", sources)
    assert cite.excerpt.startswith("Acme Handbook.")


def test_excerpt_per_source_uses_only_claims_citing_it():
    sources = [_src(1, HANDBOOK), _src(2, "Expenses need receipts within 30 days.")]
    _, cites = extract_citations("Sick leave is 10 days [1]. Receipts are required [2].", sources)
    assert "sick leave" in cites[0].excerpt
    assert cites[1].excerpt == "Expenses need receipts within 30 days."
