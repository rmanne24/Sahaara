"""add policy clause provenance and classification

Revision ID: a4c9e21b7d10
Revises: dcf171e95059
Create Date: 2026-12-12 14:05:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "a4c9e21b7d10"
down_revision: str | None = "dcf171e95059"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("policy_clauses", schema=None) as batch_op:
        batch_op.add_column(sa.Column("document_id", sa.String(length=36), nullable=True))
        batch_op.add_column(
            sa.Column(
                "clause_type",
                sa.String(length=30),
                nullable=False,
                server_default="general",
            )
        )
        batch_op.add_column(
            sa.Column(
                "source",
                sa.String(length=24),
                nullable=False,
                server_default="seed_template",
            )
        )
        batch_op.create_index(
            batch_op.f("ix_policy_clauses_document_id"), ["document_id"], unique=False
        )
        batch_op.create_foreign_key(
            "fk_policy_clauses_document_id_documents",
            "documents",
            ["document_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("policy_clauses", schema=None) as batch_op:
        batch_op.drop_constraint("fk_policy_clauses_document_id_documents", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_policy_clauses_document_id"))
        batch_op.drop_column("source")
        batch_op.drop_column("clause_type")
        batch_op.drop_column("document_id")
