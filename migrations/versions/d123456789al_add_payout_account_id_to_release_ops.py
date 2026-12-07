"""add payout_account_id to release_operations table

Revision ID: d123456789al
Revises: d123456789ak
Create Date: 2026-12-06 02:00:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'd123456789al'
down_revision = 'd123456789ak'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'release_operations',
        sa.Column('payout_account_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('payout_accounts.id'), nullable=True)
    )


def downgrade() -> None:
    op.drop_column('release_operations', 'payout_account_id')
