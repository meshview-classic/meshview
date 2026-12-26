"""Add the radio preset to packet and packet_seen

Revision ID: 9c1f4b7a2e60
Revises: 7b3e9d5a1c24
Create Date: 2026-12-27 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9c1f4b7a2e60"
down_revision: str | None = "7b3e9d5a1c24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ("packet", "packet_seen")


def upgrade() -> None:
    # A nullable column without a default is added without copying the table, so this is
    # quick on a large database. Packets stored before stay without a preset.
    for table in TABLES:
        op.add_column(table, sa.Column("preset", sa.String(), nullable=True))


def downgrade() -> None:
    for table in TABLES:
        op.drop_column(table, "preset")
