import datetime as dt

from pydantic import BaseModel


class DailyQuestions(BaseModel):
    date: dt.date
    questions: int
    unanswered: int


class KnowledgeGap(BaseModel):
    question: str
    times_asked: int
    last_asked: dt.datetime


class NegativeFeedback(BaseModel):
    question: str
    answer: str
    comment: str | None
    at: dt.datetime


class CitedDocument(BaseModel):
    document_id: str
    document_name: str
    citations: int


class Insights(BaseModel):
    days: int
    questions: int
    answered: int
    unanswered: int
    answer_rate: float | None  # answered / questions
    grounded_rate: float | None  # grounded / answered
    helpful: int
    not_helpful: int
    satisfaction: float | None  # helpful / rated
    avg_latency_ms: int | None
    p95_latency_ms: int | None
    active_askers: int
    per_day: list[DailyQuestions]
    knowledge_gaps: list[KnowledgeGap]
    negative_feedback: list[NegativeFeedback]
    top_documents: list[CitedDocument]
