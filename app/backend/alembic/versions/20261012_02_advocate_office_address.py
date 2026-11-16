"""Advocate office address for the public profile.

Revision ID: 20261012_02_adv_office_address
Revises: 20261012_01_case_clients
Create Date: 2026-10-12 00:10:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20261012_02_adv_office_address"
down_revision = "20261012_01_case_clients"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("advocate_profiles", sa.Column("office_address", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("advocate_profiles", "office_address")
