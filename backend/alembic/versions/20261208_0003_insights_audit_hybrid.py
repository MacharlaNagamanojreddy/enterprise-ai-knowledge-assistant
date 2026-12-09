"""answer analytics, feedback, audit log, keyword search index

- messages: found, grounded, latency_ms, model, feedback, feedback_comment
- audit_events table
- GIN full-text index on document_chunks content (hybrid keyword + vector retrieval)

Revision ID: 0003_insights_audit
Revises: 0002_roles_workspace
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_insights_audit"
down_revision: str | None = "0002_roles_workspace"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("found", sa.Boolean()))
    op.add_column("messages", sa.Column("grounded", sa.Boolean()))
    op.add_column("messages", sa.Column("latency_ms", sa.Integer()))
    op.add_column("messages", sa.Column("model", sa.String(120)))
    op.add_column("messages", sa.Column("feedback", sa.SmallInteger()))
    op.add_column("messages", sa.Column("feedback_comment", sa.Text()))

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("actor_email", sa.String(320)),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("target_type", sa.String(40)),
        sa.Column("target_id", sa.String(64)),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_audit_events_created", "audit_events", ["created_at"])
    op.create_index("ix_audit_events_action", "audit_events", ["action"])
    op.create_index("ix_audit_events_actor_id", "audit_events", ["actor_id"])

    # Expression index used by keyword retrieval: to_tsvector('english', content) @@ query
    op.execute(
        "CREATE INDEX ix_document_chunks_content_fts ON document_chunks "
        "USING gin (to_tsvector('english', content))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_content_fts")
    op.drop_table("audit_events")
    for col in ("feedback_comment", "feedback", "model", "latency_ms", "grounded", "found"):
        op.drop_column("messages", col)
