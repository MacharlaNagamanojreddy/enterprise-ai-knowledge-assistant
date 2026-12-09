"""Turn the model's [n] markers into verified citations.

Only markers that refer to a source actually given to the model become citations;
any other number is removed from the answer text, so a citation can never be invented.
"""

import re
import uuid
from dataclasses import dataclass

from app.rag.retrieval import RetrievedChunk

_MARKER = re.compile(r"\[(\s*\d+\s*(?:,\s*\d+\s*)*)\]")
_SPACE_BEFORE_PUNCT = re.compile(r"[ \t]+([.,;:!?])")
_MULTI_SPACE = re.compile(r"[ \t]{2,}")

EXCERPT_CHARS = 300


@dataclass(frozen=True)
class Citation:
    number: int
    document_id: uuid.UUID
    document_name: str
    chunk_id: uuid.UUID
    chunk_index: int
    page_start: int | None
    page_end: int | None
    excerpt: str
    score: float


def make_excerpt(text: str, limit: int = EXCERPT_CHARS) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(",;:") + "…"


_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_WORD = re.compile(r"[a-z0-9]{3,}")


def relevant_excerpt(content: str, claims: str, limit: int = EXCERPT_CHARS) -> str:
    """Excerpt starting at the chunk sentence that best supports the cited claims.

    A chunk can be ~500 tokens; its first 300 characters often aren't the part the
    answer relied on. Sentences are scored by word overlap with the answer sentences
    that cite this source; the excerpt starts at the best one (with "…" if trimmed).
    """
    sentences = _SENTENCE.split(" ".join(content.split()))
    claim_words = set(_WORD.findall(claims.lower()))
    if len(sentences) <= 1 or not claim_words:
        return make_excerpt(content, limit)
    scores = [len(claim_words & set(_WORD.findall(s.lower()))) for s in sentences]
    best = max(range(len(sentences)), key=lambda i: (scores[i], -i))
    if scores[best] == 0:
        return make_excerpt(content, limit)
    excerpt = make_excerpt(" ".join(sentences[best:]), limit)
    return ("…" + excerpt) if best > 0 else excerpt


def extract_citations(answer: str, sources: list[RetrievedChunk]) -> tuple[str, list[Citation]]:
    """Return (answer with invalid markers removed, citations in numeric order)."""
    valid = set(range(1, len(sources) + 1))
    used: set[int] = set()

    def rewrite(match: re.Match) -> str:
        numbers = [int(x) for x in match.group(1).split(",")]
        kept = list(dict.fromkeys(n for n in numbers if n in valid))
        used.update(kept)
        return "".join(f"[{n}]" for n in kept)

    cleaned = _MARKER.sub(rewrite, answer)
    cleaned = _SPACE_BEFORE_PUNCT.sub(r"\1", cleaned)
    cleaned = _MULTI_SPACE.sub(" ", cleaned).strip()

    citations = []
    for n in sorted(used):
        s = sources[n - 1]
        claims = " ".join(sent for sent in _SENTENCE.split(cleaned) if f"[{n}]" in sent)
        citations.append(
            Citation(
                number=n,
                document_id=s.document_id,
                document_name=s.document_name,
                chunk_id=s.chunk_id,
                chunk_index=s.chunk_index,
                page_start=s.page_start,
                page_end=s.page_end,
                excerpt=relevant_excerpt(s.content, claims),
                score=s.score,
            )
        )
    return cleaned, citations
