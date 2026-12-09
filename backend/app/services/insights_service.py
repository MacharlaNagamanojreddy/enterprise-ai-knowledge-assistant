"""Workspace answer analytics for managers: how well the assistant serves people, and
which questions the documents can't answer yet (knowledge gaps).

Anonymous by design: aggregates and question text only, never who asked. Pairs each
question with the assistant reply that follows it in the same conversation. Aggregation
runs in Python, which is fine for thousands of messages; at larger scale move it to SQL
or a nightly rollup table.
"""

import datetime as dt
import re
from collections import Counter, defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation, Message, MessageRole
from app.schemas.insights import (
    CitedDocument,
    DailyQuestions,
    Insights,
    KnowledgeGap,
    NegativeFeedback,
)

_NORMALIZE = re.compile(r"[^a-z0-9 ]+")


def _normalize(question: str) -> str:
    return " ".join(_NORMALIZE.sub(" ", question.lower()).split())


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


class InsightsService:
    def __init__(self, db: Session):
        self.db = db

    def compute(self, days: int = 30) -> Insights:
        now = dt.datetime.now(dt.UTC)
        since = (now - dt.timedelta(days=days - 1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        rows = self.db.execute(
            select(Message, Conversation.owner_id)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(Message.created_at >= since)
            .order_by(Message.conversation_id, Message.created_at, Message.id)
        ).all()

        pairs: list[tuple[Message, Message | None, object]] = []
        for i, (msg, owner) in enumerate(rows):
            if msg.role != MessageRole.USER:
                continue
            nxt = rows[i + 1][0] if i + 1 < len(rows) else None
            reply = (
                nxt
                if nxt is not None
                and nxt.role == MessageRole.ASSISTANT
                and nxt.conversation_id == msg.conversation_id
                else None
            )
            pairs.append((msg, reply, owner))

        answers = [r for _, r, _ in pairs if r is not None]
        answered = [r for r in answers if r.found]
        unanswered_pairs = [(q, r) for q, r, _ in pairs if r is not None and r.found is False]
        helpful = sum(1 for r in answers if r.feedback == 1)
        not_helpful = sum(1 for r in answers if r.feedback == -1)
        latencies = sorted(r.latency_ms for r in answers if r.latency_ms is not None)

        # questions per day
        per_day_q: Counter = Counter()
        per_day_u: Counter = Counter()
        for q, r, _ in pairs:
            d = q.created_at.astimezone(dt.UTC).date()
            per_day_q[d] += 1
            if r is not None and r.found is False:
                per_day_u[d] += 1
        today = now.date()
        series = [today - dt.timedelta(days=i) for i in range(min(days, 30) - 1, -1, -1)]

        # knowledge gaps: repeated unanswered questions first
        gaps: dict[str, list] = defaultdict(list)
        for q, _ in unanswered_pairs:
            gaps[_normalize(q.content)].append(q)
        knowledge_gaps = sorted(
            (
                KnowledgeGap(
                    question=max(qs, key=lambda m: m.created_at).content,
                    times_asked=len(qs),
                    last_asked=max(m.created_at for m in qs),
                )
                for qs in gaps.values()
            ),
            key=lambda g: (-g.times_asked, -g.last_asked.timestamp()),
        )[:10]

        negatives = sorted(
            (
                NegativeFeedback(
                    question=q.content,
                    answer=r.content[:300],
                    comment=r.feedback_comment,
                    at=r.created_at,
                )
                for q, r, _ in pairs
                if r is not None and r.feedback == -1
            ),
            key=lambda n: -n.at.timestamp(),
        )[:10]

        cited: Counter = Counter()
        names: dict[str, str] = {}
        for r in answered:
            for doc_id in {
                c.get("document_id") for c in (r.citations or []) if c.get("document_id")
            }:
                cited[doc_id] += 1
            for c in r.citations or []:
                if c.get("document_id"):
                    names[c["document_id"]] = c.get("document_name", "")
        top_documents = [
            CitedDocument(document_id=d, document_name=names.get(d, ""), citations=n)
            for d, n in cited.most_common(5)
        ]

        return Insights(
            days=days,
            questions=len(pairs),
            answered=len(answered),
            unanswered=len(unanswered_pairs),
            answer_rate=_rate(len(answered), len(answers)),
            grounded_rate=_rate(sum(1 for r in answered if r.grounded), len(answered)),
            helpful=helpful,
            not_helpful=not_helpful,
            satisfaction=_rate(helpful, helpful + not_helpful),
            avg_latency_ms=int(sum(latencies) / len(latencies)) if latencies else None,
            p95_latency_ms=latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]
            if latencies
            else None,
            active_askers=len({owner for _, _, owner in pairs}),
            per_day=[
                DailyQuestions(
                    date=d, questions=per_day_q.get(d, 0), unanswered=per_day_u.get(d, 0)
                )
                for d in series
            ],
            knowledge_gaps=knowledge_gaps,
            negative_feedback=negatives,
            top_documents=top_documents,
        )
