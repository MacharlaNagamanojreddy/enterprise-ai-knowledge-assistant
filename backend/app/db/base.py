"""Declarative base. Models import Base from here; Alembic reads Base.metadata."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
