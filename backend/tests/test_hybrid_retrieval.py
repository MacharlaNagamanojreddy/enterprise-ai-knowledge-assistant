"""Reciprocal Rank Fusion (pure) and hybrid keyword + vector retrieval on PostgreSQL."""

import uuid

import pytest

from app.rag.retrieval import RRF_K, Retriever, reciprocal_rank_fusion
from tests.test_retrieval_pg import _doc, _kb, _user
from tests.test_retrieval_pg import _pg_engine as _pg_engine  # noqa: F401
from tests.test_retrieval_pg import engine as engine  # noqa: F401  (PostgreSQL engine override)


def test_rrf_rewards_items_ranked_well_by_both_lists():
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    scores = reciprocal_rank_fusion([[a, b, c], [b, c]])
    assert scores[b] > scores[a]  # 2nd + 1st beats 1st alone
    assert scores[a] == pytest.approx(1 / (RRF_K + 1))
    assert scores[b] == pytest.approx(1 / (RRF_K + 2) + 1 / (RRF_K + 1))


def test_rrf_empty():
    assert reciprocal_rank_fusion([[], []]) == {}


CODE_DOC = "Travel requests for project ZX4471 require director approval and a cost estimate."
NOISE = [f"General travel guidance item {i} about booking flights and hotels." for i in range(8)]


def test_exact_term_is_found_by_keyword_search(db, embedder):
    user = _user(db, "a@x.com")
    kb = _kb(db, user)
    _doc(db, embedder, kb, NOISE + [CODE_DOC])
    hits = Retriever(db, embedder).search("ZX4471 approval", top_k=3, min_score=0.0)
    assert hits[0].content == CODE_DOC
    assert set(hits[0].match) == {"semantic", "keyword"}


def test_keyword_match_rescues_chunk_just_below_semantic_threshold(db, embedder):
    user = _user(db, "a@x.com")
    kb = _kb(db, user)
    _doc(db, embedder, kb, [CODE_DOC])
    query = "ZX4471"
    cos = (
        Retriever(db, embedder).search_by_vector(embedder.embed_query(query), min_score=-1)[0].score
    )

    # Semantic-only retrieval drops it once the threshold is just above its similarity...
    strict = cos + 0.05
    assert (
        Retriever(db, embedder).search_by_vector(embedder.embed_query(query), min_score=strict)
        == []
    )
    # ...hybrid keeps it, because the exact term matched (within the keyword slack).
    [hit] = Retriever(db, embedder, keyword_slack=0.15).search(query, min_score=strict)
    assert hit.match == ("keyword",)
    # With no slack, the honesty floor applies to keyword matches too.
    assert Retriever(db, embedder, keyword_slack=0.0).search(query, min_score=strict) == []


def test_unrelated_question_still_returns_nothing(db, embedder):
    user = _user(db, "a@x.com")
    _doc(db, embedder, _kb(db, user), [CODE_DOC] + NOISE)
    assert Retriever(db, embedder).search("quantum chromodynamics lattice", min_score=0.2) == []


def test_stopword_only_query_does_not_break_keyword_search(db, embedder):
    user = _user(db, "a@x.com")
    _doc(db, embedder, _kb(db, user), [CODE_DOC])
    assert isinstance(Retriever(db, embedder).search("the and of", min_score=0.0), list)
