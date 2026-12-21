"""add daily top-up ledger kind

Revision ID: 7d3e1f2a9b40
Revises: 5ab7561c93b2
Create Date: 2026-12-21 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = '7d3e1f2a9b40'
down_revision: Union[str, Sequence[str], None] = '5ab7561c93b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Ledger entries for the daily top-up. Adds an enum value only; no existing rows change."""
    op.execute("ALTER TYPE ledger_kind ADD VALUE IF NOT EXISTS 'DAILY_TOPUP'")


def downgrade() -> None:
    """Postgres can't drop an enum value; top-ups become notes on admin adjustments.

    Amounts are untouched, so every user's ledger still sums to their balance.
    """
    op.execute(
        "UPDATE ledger_entries SET kind = 'ADMIN_ADJUSTMENT', note = 'Daily top-up' "
        "WHERE kind = 'DAILY_TOPUP'"
    )
