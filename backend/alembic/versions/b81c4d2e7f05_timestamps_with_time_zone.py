"""created_at and updated_at with time zone

Revision ID: b81c4d2e7f05
Revises: 7d3e1f2a9b40
Create Date: 2026-12-21 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'b81c4d2e7f05'
down_revision: Union[str, Sequence[str], None] = '7d3e1f2a9b40'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Every table using TimestampMixin. Its columns were `timestamp without time zone` holding the
# DB server's now() in UTC, so the API sent them with no offset and browsers read them as local
# time (ledger times showed hours off). Every other timestamp column is already timestamptz.
TABLES = ('users', 'games', 'odds_lines', 'bets', 'ledger_entries', 'email_verification_tokens')
COLUMNS = ('created_at', 'updated_at')


def upgrade() -> None:
    """Existing values are UTC (the server's time zone, as 044ac9ec9e67 also assumes)."""
    for table in TABLES:
        for column in COLUMNS:
            op.execute(
                f"ALTER TABLE {table} ALTER COLUMN {column} TYPE timestamptz "
                f"USING {column} AT TIME ZONE 'UTC'"
            )


def downgrade() -> None:
    for table in TABLES:
        for column in COLUMNS:
            op.execute(
                f"ALTER TABLE {table} ALTER COLUMN {column} TYPE timestamp "
                f"USING {column} AT TIME ZONE 'UTC'"
            )
