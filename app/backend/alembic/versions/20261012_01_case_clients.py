"""Case ownership and case-client linkage.

Records which user created each case, and lets that advocate attach
citizen clients who may then read the case.

Revision ID: 20261012_01_case_clients
Revises: 20260507_02_inv_summary_v1_0
Create Date: 2026-10-12 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261012_01_case_clients"
down_revision = "20260507_02_inv_summary_v1_0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_documents_created_by_user_id",
        "documents",
        ["created_by_user_id"],
        unique=False,
    )

    op.create_table(
        "case_clients",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "citizen_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "added_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint(
            "document_id",
            "citizen_user_id",
            name="uq_case_clients_document_citizen",
        ),
    )
    op.create_index(
        "ix_case_clients_citizen_user_id",
        "case_clients",
        ["citizen_user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_case_clients_citizen_user_id", table_name="case_clients")
    op.drop_table("case_clients")
    op.drop_index("ix_documents_created_by_user_id", table_name="documents")
    op.drop_column("documents", "created_by_user_id")
