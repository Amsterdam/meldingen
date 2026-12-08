"""add parent updated_at snapshot

Revision ID: b84e5a1d6c93
Revises: f42c84a1b866
Create Date: 2026-12-02

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b84e5a1d6c93"
down_revision: str | None = "f42c84a1b866"
branch_labels: str | Sequence[str] | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column("note", sa.Column("parent_updated_at_snapshot", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("note", "parent_updated_at_snapshot")
