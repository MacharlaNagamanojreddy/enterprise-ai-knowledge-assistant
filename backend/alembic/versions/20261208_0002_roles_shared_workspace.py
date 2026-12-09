"""roles and shared company workspace

- users.role (viewer/member/manager/admin); the earliest existing user becomes admin
- knowledge base names unique across the workspace (case-insensitive) instead of per owner

Revision ID: 0002_roles_workspace
Revises: 0001_initial
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_roles_workspace"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "role",
            sa.Enum(
                "viewer",
                "member",
                "manager",
                "admin",
                name="user_role",
                native_enum=False,
                length=20,
            ),
            nullable=False,
            server_default="member",
        ),
    )
    # Someone must be able to manage users after upgrading: promote the first account.
    op.execute(
        "UPDATE users SET role = 'admin' "
        "WHERE id = (SELECT id FROM users ORDER BY created_at, id LIMIT 1)"
    )

    # Fails loudly if two users already created knowledge bases with the same name;
    # rename one of them before upgrading in that case.
    op.drop_constraint("uq_knowledge_bases_owner_name", "knowledge_bases", type_="unique")
    op.create_index(
        "uq_knowledge_bases_name_lower",
        "knowledge_bases",
        [sa.text("lower(name)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_knowledge_bases_name_lower", table_name="knowledge_bases")
    op.create_unique_constraint(
        "uq_knowledge_bases_owner_name", "knowledge_bases", ["owner_id", "name"]
    )
    op.drop_column("users", "role")
