"""Hybrid retrieval over document chunks: pgvector semantic search + PostgreSQL full-text
keyword search, merged with Reciprocal Rank Fusion (RRF).

Why hybrid: embeddings capture meaning ("vacation" ~ "annual leave") but are weak on exact
tokens such as policy codes, product names and numbers; keyword search is the opposite.
RRF combines the two rankings without having to calibrate their very different scores.

Honesty guard: every returned chunk must still clear a cosine-similarity floor. Keyword
matches get a small allowance below the semantic threshold (`keyword_slack`) because an
exact term match is strong evidence; unrelated questions still retrieve nothing.

Knowledge bases are shared across the workspace, so every active user searches the same
corpus. Scope and status filters live in the same SQL as the searches, so only fully
processed documents in scope are ever matched.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field

from sqlalchemy import Select, Text, func, literal_column, select, text
from sqlalchemy.orm import Session

from app.models.chunk import DocumentChunk
from app.models.document import Document, DocumentStatus
from app.rag.embeddings import EmbeddingProvider

RRF_K = 60  # standard RRF damping constant (Cormack et al., 2009)
CANDIDATES_PER_LIST = 4  # each retriever contributes top_k * this many candidates


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_name: str
    knowledge_base_id: uuid.UUID
    chunk_index: int
    content: str
    page_start: int | None
    page_end: int | None
    score: float  # cosine similarity in [-1, 1]; higher is more relevant
    match: tuple[str, ...] = field(default=("semantic",))  # which retrievers found it


def reciprocal_rank_fusion(rankings: Sequence[Sequence[uuid.UUID]], k: int = RRF_K) -> dict:
    """Fuse ranked id lists: score(id) = sum over lists of 1 / (k + rank), rank from 1."""
    scores: dict[uuid.UUID, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    return scores


class Retriever:
    def __init__(self, db: Session, embedder: EmbeddingProvider, keyword_slack: float = 0.15):
        self.db = db
        self.embedder = embedder
        self.keyword_slack = keyword_slack

    @property
    def _postgres(self) -> bool:
        return self.db.get_bind().dialect.name == "postgresql"

    def search(
        self,
        query: str,
        *,
        knowledge_base_ids: list[uuid.UUID] | None = None,
        top_k: int = 5,
        min_score: float = 0.0,
    ) -> list[RetrievedChunk]:
        query = query.strip()
        if not query or (knowledge_base_ids is not None and not knowledge_base_ids):
            return []
        vector = self.embedder.embed_query(query)
        if not self._postgres:  # SQLite (unit tests): semantic only
            return self.search_by_vector(
                vector, knowledge_base_ids=knowledge_base_ids, top_k=top_k, min_score=min_score
            )

        n = max(top_k * CANDIDATES_PER_LIST, 20)
        semantic = self._semantic_rows(vector, knowledge_base_ids, n)
        keyword = self._keyword_rows(query, vector, knowledge_base_ids, n)

        floor_semantic, floor_keyword = min_score, min_score - self.keyword_slack
        semantic = [r for r in semantic if r[2] >= floor_semantic]
        keyword = [r for r in keyword if r[2] >= floor_keyword]

        fused = reciprocal_rank_fusion([[r[0].id for r in semantic], [r[0].id for r in keyword]])
        rows = {r[0].id: r for r in semantic + keyword}
        sources: dict[uuid.UUID, list[str]] = {}
        for name, lst in (("semantic", semantic), ("keyword", keyword)):
            for r in lst:
                sources.setdefault(r[0].id, []).append(name)

        ordered = sorted(fused, key=lambda cid: (-fused[cid], -rows[cid][2], str(cid)))[:top_k]
        return [self._to_result(*rows[cid][:3], match=tuple(sources[cid])) for cid in ordered]

    # ---------- semantic only (kept for callers that already have a vector) ----------

    def search_by_vector(
        self,
        vector: list[float],
        *,
        knowledge_base_ids: list[uuid.UUID] | None = None,
        top_k: int = 5,
        min_score: float = 0.0,
    ) -> list[RetrievedChunk]:
        if knowledge_base_ids is not None and not knowledge_base_ids:
            return []
        rows = self._semantic_rows(vector, knowledge_base_ids, top_k)
        results = [self._to_result(*r) for r in rows if r[2] >= min_score]
        results.sort(key=lambda r: (-r.score, str(r.chunk_id)))
        return results

    # ---------- queries ----------

    def _base(self, vector: list[float], knowledge_base_ids) -> tuple[Select, object]:
        distance = DocumentChunk.embedding.cosine_distance(vector).label("distance")
        stmt = (
            select(DocumentChunk, Document.filename, distance)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(Document.status == DocumentStatus.READY, DocumentChunk.embedding.is_not(None))
        )
        if knowledge_base_ids is not None:
            stmt = stmt.where(DocumentChunk.knowledge_base_id.in_(knowledge_base_ids))
        return stmt, distance

    def _semantic_rows(self, vector, knowledge_base_ids, limit: int):
        stmt, distance = self._base(vector, knowledge_base_ids)
        if self._postgres:
            # With filters, a plain HNSW scan can return fewer than `limit` rows; iterative
            # scans (pgvector >= 0.8) keep searching until the filtered limit is met.
            self.db.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
        rows = self.db.execute(stmt.order_by(distance, DocumentChunk.id).limit(limit)).all()
        return [(chunk, name, 1.0 - float(dist)) for chunk, name, dist in rows]

    def _keyword_rows(self, query: str, vector, knowledge_base_ids, limit: int):
        """Full-text match with OR semantics, ranked by ts_rank_cd. Uses the GIN index on
        to_tsvector('english', content)."""
        tsvector = func.to_tsvector(literal_column("'english'"), DocumentChunk.content)
        # plainto_tsquery ANDs every word; questions rarely contain *all* words of a
        # passage, so rewrite the lexemes to OR and let ranking order them.
        tsquery = func.replace(
            func.plainto_tsquery(literal_column("'english'"), query).cast(Text), "&", "|"
        )
        tsquery = func.to_tsquery(literal_column("'english'"), tsquery)
        stmt, _distance = self._base(vector, knowledge_base_ids)
        rank = func.ts_rank_cd(tsvector, tsquery).label("rank")
        stmt = stmt.add_columns(rank).where(tsvector.op("@@")(tsquery))
        rows = self.db.execute(stmt.order_by(rank.desc(), DocumentChunk.id).limit(limit)).all()
        return [(chunk, name, 1.0 - float(dist)) for chunk, name, dist, _rank in rows]

    @staticmethod
    def _to_result(chunk: DocumentChunk, filename: str, score: float, match=("semantic",)):
        meta = chunk.chunk_metadata or {}
        return RetrievedChunk(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            document_name=filename,
            knowledge_base_id=chunk.knowledge_base_id,
            chunk_index=chunk.chunk_index,
            content=chunk.content,
            page_start=meta.get("page_start"),
            page_end=meta.get("page_end"),
            score=round(score, 4),
            match=tuple(match),
        )
