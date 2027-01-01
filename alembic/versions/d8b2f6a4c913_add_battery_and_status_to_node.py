"""Add the latest battery and status message to node

Revision ID: d8b2f6a4c913
Revises: c5e8a1f3d720
Create Date: 2026-12-31 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d8b2f6a4c913"
down_revision: str | None = "c5e8a1f3d720"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Nullable columns without a default are added without copying the table, so this is
    # quick on a large database. They fill as the nodes send their battery and status again.
    op.add_column("node", sa.Column("status", sa.String(), nullable=True))
    op.add_column("node", sa.Column("status_us", sa.BigInteger(), nullable=True))
    op.add_column("node", sa.Column("battery_level", sa.Integer(), nullable=True))
    op.add_column("node", sa.Column("battery_us", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    for name in ("battery_us", "battery_level", "status_us", "status"):
        op.drop_column("node", name)
