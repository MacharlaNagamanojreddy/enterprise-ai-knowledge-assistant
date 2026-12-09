# ruff: noqa: E501  (Markdown report template lines)
"""Evaluate retrieval and answer quality on a labelled question set.

    DATABASE_URL=... python scripts/evaluate_rag.py            # demo/eval/questions.json
    python scripts/evaluate_rag.py --output ../docs/EVALUATION.md

Uses the real configured embedding and LLM providers against the documents in the
database (seed them first with scripts/seed_demo.py). Reports:

Retrieval (answerable questions), semantic-only vs hybrid:
  hit@1, hit@5  - expected document is the top / among the top 5 retrieved passages
  MRR           - mean reciprocal rank of the expected document
Answers (end to end through the RAG pipeline):
  correct       - answerable: found, cites the expected document, contains every expected fact
  declined      - unanswerable: the assistant said the documents don't cover it
  hallucination - unanswerable questions that were answered anyway (lower is better)
"""

import argparse
import json
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.rag.embeddings import get_embedding_provider  # noqa: E402
from app.rag.llm import get_llm_provider  # noqa: E402
from app.rag.pipeline import RAGPipeline  # noqa: E402
from app.rag.retrieval import Retriever  # noqa: E402

ANSWERABLE = {"answerable", "paraphrase", "keyword"}


class CachingEmbedder:
    """Embed each query once even though both retrieval modes need it."""

    def __init__(self, inner):
        self.inner, self.dimensions, self._cache = inner, inner.dimensions, {}

    def embed_query(self, text):
        if text not in self._cache:
            self._cache[text] = self.inner.embed_query(text)
        return self._cache[text]

    def embed_documents(self, texts):
        return self.inner.embed_documents(texts)


def _rank(hits, expected: str) -> int | None:
    for i, h in enumerate(hits, start=1):
        if h.document_name == expected:
            return i
    return None


def _norm(s: str) -> str:
    return s.lower().replace(",", "").replace("’", "'")


def _retrieval_metrics(ranks: list[int | None]) -> dict:
    n = len(ranks) or 1
    return {
        "hit@1": sum(1 for r in ranks if r == 1) / n,
        "hit@5": sum(1 for r in ranks if r is not None and r <= 5) / n,
        "mrr": sum(1 / r for r in ranks if r) / n,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--questions", default=str(ROOT / "demo" / "eval" / "questions.json"))
    parser.add_argument("--output", help="write a Markdown report here")
    args = parser.parse_args()

    settings = get_settings()
    items = json.loads(Path(args.questions).read_text())["items"]
    embedder = CachingEmbedder(get_embedding_provider(settings))
    llm = get_llm_provider(settings)

    rows = []
    with SessionLocal() as db:
        retriever = Retriever(db, embedder, settings.retrieval_keyword_slack)
        pipeline = RAGPipeline(retriever, llm, settings)
        for it in items:
            q = it["question"]
            semantic = retriever.search_by_vector(
                embedder.embed_query(q), top_k=5, min_score=settings.retrieval_min_score
            )
            hybrid = retriever.search(q, top_k=5, min_score=settings.retrieval_min_score)
            started = time.perf_counter()
            ans = pipeline.answer(q)
            latency = time.perf_counter() - started
            db.rollback()  # end the read transaction between questions

            cited = {c.document_name for c in ans.citations}
            if it["type"] in ANSWERABLE:
                facts_ok = all(_norm(f) in _norm(ans.answer) for f in it["expected_facts"])
                correct = ans.found and it["expected_document"] in cited and facts_ok
                verdict = "correct" if correct else ("not found" if not ans.found else "wrong")
            else:
                correct = not ans.found
                verdict = "declined" if correct else "HALLUCINATED"
            rows.append(
                {
                    **it,
                    "semantic_rank": _rank(semantic, it.get("expected_document", "")),
                    "hybrid_rank": _rank(hybrid, it.get("expected_document", "")),
                    "hybrid_match": sorted({m for h in hybrid[:1] for m in h.match}),
                    "found": ans.found,
                    "grounded": ans.grounded,
                    "cited": sorted(cited),
                    "correct": correct,
                    "verdict": verdict,
                    "latency_s": round(latency, 2),
                    "answer": ans.answer,
                }
            )
            print(f"{verdict:>12}  {latency:5.1f}s  {q}")

    answerable = [r for r in rows if r["type"] in ANSWERABLE]
    unanswerable = [r for r in rows if r["type"] not in ANSWERABLE]
    sem = _retrieval_metrics([r["semantic_rank"] for r in answerable])
    hyb = _retrieval_metrics([r["hybrid_rank"] for r in answerable])
    latencies = sorted(r["latency_s"] for r in rows)
    summary = {
        "questions": len(rows),
        "answer_accuracy": sum(r["correct"] for r in answerable) / len(answerable),
        "decline_accuracy": sum(r["correct"] for r in unanswerable) / max(1, len(unanswerable)),
        "hallucinations": sum(not r["correct"] for r in unanswerable),
        "grounded_rate": sum(r["grounded"] for r in answerable if r["found"])
        / max(1, sum(r["found"] for r in answerable)),
        "latency_p50": statistics.median(latencies),
        "latency_p95": latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))],
        "semantic": sem,
        "hybrid": hyb,
    }
    print(json.dumps(summary, indent=2))

    if args.output:
        Path(args.output).write_text(_report(summary, rows, settings))
        print(f"Wrote {args.output}")
    return 0


def _report(s: dict, rows: list[dict], settings) -> str:
    pct = lambda v: f"{v * 100:.0f}%"  # noqa: E731
    by_type: dict[str, list] = {}
    for r in rows:
        by_type.setdefault(r["type"], []).append(r)
    lines = [
        "# RAG evaluation",
        "",
        f"Generated by `backend/scripts/evaluate_rag.py` on {datetime.now(UTC):%Y-%m-%d} against the demo documents, "
        f"with **{settings.llm_model}** and **{settings.embedding_model}** "
        f"(top-k {settings.retrieval_top_k}, min score {settings.retrieval_min_score}, keyword slack {settings.retrieval_keyword_slack}).",
        "Question set: [`demo/eval/questions.json`](../demo/eval/questions.json). "
        f"{len(rows)} questions: " + ", ".join(f"{len(v)} {k}" for k, v in by_type.items()) + ".",
        "",
        "## Summary",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Answer accuracy (answerable: right document cited **and** expected facts present) | **{pct(s['answer_accuracy'])}** |",
        f"| Correctly declined (unanswerable) | **{pct(s['decline_accuracy'])}** |",
        f"| Hallucinations on unanswerable questions | **{s['hallucinations']}** |",
        f"| Grounded answers (verified citation) | {pct(s['grounded_rate'])} |",
        f"| Latency p50 / p95 (retrieval + generation) | {s['latency_p50']:.1f}s / {s['latency_p95']:.1f}s |",
        "",
        "## Retrieval: semantic only vs hybrid",
        "",
        "| | hit@1 | hit@5 | MRR |",
        "|---|---|---|---|",
        f"| Semantic (pgvector) | {pct(s['semantic']['hit@1'])} | {pct(s['semantic']['hit@5'])} | {s['semantic']['mrr']:.2f} |",
        f"| Hybrid (pgvector + full-text, RRF) | {pct(s['hybrid']['hit@1'])} | {pct(s['hybrid']['hit@5'])} | {s['hybrid']['mrr']:.2f} |",
        "",
        "## Per question",
        "",
        "| Type | Question | Verdict | Semantic rank | Hybrid rank | Latency |",
        "|---|---|---|---|---|---|",
    ]

    def rank(row: dict, value: int | None) -> str:
        if row["type"] not in ANSWERABLE:
            return "—"
        return str(value) if value else "miss"

    for r in rows:
        lines.append(
            f"| {r['type']} | {r['question']} | {r['verdict']} | {rank(r, r['semantic_rank'])} | "
            f"{rank(r, r['hybrid_rank'])} | {r['latency_s']}s |"
        )
    lines += [
        "",
        "Re-run after changing chunking, thresholds or models to compare like for like.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
