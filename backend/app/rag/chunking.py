"""Split cleaned page text into overlapping, token-bounded chunks.

Units are sentences (so overlap can be fine-grained); a sentence larger than the chunk
size is split on token boundaries. Sentences of one paragraph are re-joined with a space
and paragraphs with a blank line, so chunk text keeps the document's structure. Units are packed
greedily into chunks, and each new chunk starts with the trailing units of the previous
one (up to `overlap_tokens`) so an answer that spans a boundary is still retrievable.
"""

import re
from dataclasses import dataclass, field

from app.rag.cleaning import clean_text
from app.rag.extraction import PageText
from app.rag.tokens import count_tokens, split_by_tokens

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")


@dataclass(frozen=True)
class _Unit:
    text: str
    tokens: int
    page: int | None
    paragraph: int  # units from the same paragraph are joined with a space


@dataclass(frozen=True)
class Chunk:
    index: int
    content: str
    token_count: int
    metadata: dict = field(default_factory=dict)


def _units_for_page(page: PageText, max_tokens: int, para_offset: int) -> list[_Unit]:
    units: list[_Unit] = []
    for p_idx, paragraph in enumerate(clean_text(page.text).split("\n\n")):
        if not paragraph:
            continue
        pid = para_offset + p_idx
        for sentence in _SENTENCE_END.split(paragraph):
            tokens = count_tokens(sentence)
            if tokens <= max_tokens:
                units.append(_Unit(sentence, tokens, page.page_number, pid))
            else:
                for piece in split_by_tokens(sentence, max_tokens):
                    units.append(_Unit(piece, count_tokens(piece), page.page_number, pid))
    return units


def _join(units: list[_Unit]) -> str:
    out = units[0].text
    for prev, cur in zip(units, units[1:], strict=False):
        out += (" " if cur.paragraph == prev.paragraph else "\n\n") + cur.text
    return out


def _make_chunk(index: int, units: list[_Unit]) -> Chunk:
    content = _join(units)
    pages = [u.page for u in units if u.page is not None]
    metadata = {"page_start": min(pages), "page_end": max(pages)} if pages else {}
    return Chunk(index, content, count_tokens(content), metadata)


def chunk_pages(pages: list[PageText], chunk_size: int, overlap: int) -> list[Chunk]:
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    units: list[_Unit] = []
    for page in pages:
        units.extend(_units_for_page(page, chunk_size, para_offset=len(units) * 1000))

    chunks: list[Chunk] = []
    current: list[_Unit] = []
    current_tokens = 0
    fresh = 0  # units in `current` not already emitted in a previous chunk

    for unit in units:
        if current and current_tokens + unit.tokens > chunk_size:
            chunks.append(_make_chunk(len(chunks), current))
            # Carry trailing units forward as overlap, never the whole previous chunk.
            carried: list[_Unit] = []
            carried_tokens = 0
            for prev in reversed(current[1:]):
                if carried_tokens + prev.tokens > overlap:
                    break
                carried.insert(0, prev)
                carried_tokens += prev.tokens
            if carried_tokens + unit.tokens > chunk_size:
                carried, carried_tokens = [], 0
            current, current_tokens, fresh = carried, carried_tokens, 0
        current.append(unit)
        current_tokens += unit.tokens
        fresh += 1

    if current and fresh:
        chunks.append(_make_chunk(len(chunks), current))
    return chunks
