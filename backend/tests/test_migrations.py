"""Checks the Alembic migration without a database (offline SQL rendering)."""

import io
from contextlib import redirect_stdout
from pathlib import Path

import app.models  # noqa: F401
from alembic import command
from alembic.config import Config
from app.db.base import Base

BACKEND = Path(__file__).resolve().parents[1]


def _render_upgrade_sql() -> str:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    buf = io.StringIO()
    cfg.stdout = buf
    with redirect_stdout(buf):
        command.upgrade(cfg, "head", sql=True)
    return buf.getvalue()


def test_migration_creates_every_model_table():
    sql = _render_upgrade_sql()
    for table in Base.metadata.tables:
        assert f"CREATE TABLE {table} " in sql, table


def test_migration_enables_pgvector_and_hnsw_index():
    sql = _render_upgrade_sql()
    assert "CREATE EXTENSION IF NOT EXISTS vector" in sql
    assert "embedding VECTOR(1536)" in sql
    assert "USING hnsw (embedding vector_cosine_ops)" in sql


def test_migration_columns_match_models():
    sql = _render_upgrade_sql()
    for table in Base.metadata.tables.values():
        block = sql.split(f"CREATE TABLE {table.name} (", 1)[1].split(");", 1)[0]
        for column in table.columns:
            created = f"\n    {column.name} " in block
            added = f"ALTER TABLE {table.name} ADD COLUMN {column.name} " in sql
            assert created or added, f"{table.name}.{column.name}"


def test_second_migration_adds_roles_and_workspace_unique_names():
    sql = _render_upgrade_sql()
    assert "ALTER TABLE users ADD COLUMN role VARCHAR(20) DEFAULT 'member' NOT NULL" in sql
    assert "UPDATE users SET role = 'admin'" in sql
    assert "DROP CONSTRAINT uq_knowledge_bases_owner_name" in sql
    assert (
        "CREATE UNIQUE INDEX uq_knowledge_bases_name_lower ON knowledge_bases (lower(name))" in sql
    )
