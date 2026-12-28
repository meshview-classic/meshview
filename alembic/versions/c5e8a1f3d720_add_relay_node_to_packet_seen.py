"""Add the relaying node's byte to packet_seen

Revision ID: c5e8a1f3d720
Revises: 9c1f4b7a2e60
Create Date: 2026-12-28 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c5e8a1f3d720"
down_revision: str | None = "9c1f4b7a2e60"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # A nullable column without a default is added without copying the table, so this is
    # quick on a large database. Reports stored before stay without a byte.
    op.add_column("packet_seen", sa.Column("relay_node", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("packet_seen", "relay_node")
