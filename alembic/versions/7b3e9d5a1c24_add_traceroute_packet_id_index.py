"""Add traceroute index on packet_id

Revision ID: 7b3e9d5a1c24
Revises: 44612e74a798
Create Date: 2026-12-26 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7b3e9d5a1c24"
down_revision: str | None = "44612e74a798"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEX_NAME = "idx_traceroute_packet_id"


def _has_index() -> bool:
    inspector = sa.inspect(op.get_bind())
    return INDEX_NAME in {index["name"] for index in inspector.get_indexes("traceroute")}


def upgrade() -> None:
    # models.py declares it, but no migration made it. Without it PostgreSQL reads every
    # traceroute once for each packet the cleanup deletes.
    if not _has_index():
        op.create_index(INDEX_NAME, "traceroute", ["packet_id"], unique=False)


def downgrade() -> None:
    if _has_index():
        op.drop_index(INDEX_NAME, table_name="traceroute")
