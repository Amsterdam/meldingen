"""Use the configured service level objective text for classifications.

Revision ID: d9a4e7b2c601
Revises: b84e5a1d6c93
"""

import sqlalchemy as sa
from alembic import op

from meldingen.config import settings

revision: str = "d9a4e7b2c601"
down_revision: str | None = "b84e5a1d6c93"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    default_text = settings.mail_melding_confirmation_service_belofte_default
    classification = sa.table("classification", sa.column("service_level_objective_text", sa.String()))
    op.execute(
        classification.update()
        .where(classification.c.service_level_objective_text == "-")
        .values(service_level_objective_text=default_text)
    )
    op.alter_column("classification", "service_level_objective_text", server_default=default_text)


def downgrade() -> None:
    op.alter_column("classification", "service_level_objective_text", server_default="-")
