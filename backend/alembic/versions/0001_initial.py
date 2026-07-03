"""Initial foundation migration.

Revision ID: 0001_initial
Revises:
Create Date: 2026-07-03 00:00:00.000000
"""
from __future__ import annotations

from alembic import op  # noqa: F401
import sqlalchemy as sa  # noqa: F401


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
