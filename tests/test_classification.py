from importlib import import_module
from unittest.mock import AsyncMock, Mock

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.ext.asyncio import AsyncSession

from meldingen.classification import build_classification_prompt, build_dynamic_classification_response_model
from meldingen.config import settings
from meldingen.models import Classification
from meldingen.repositories import ClassificationRepository


@pytest.mark.anyio
async def test_service_level_objective_text_backfill(monkeypatch: pytest.MonkeyPatch, db_session: AsyncSession) -> None:
    migration = import_module("migrations.versions.d9a4e7b2c601_classification_service_level_objective_text")
    default_text = "We bekijken uw melding over de buurt's openbare ruimte."
    monkeypatch.setattr(settings, "mail_melding_confirmation_service_belofte_default", default_text)
    metadata = sa.MetaData()
    classification = sa.Table(
        "classification",
        metadata,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("service_level_objective_text", sa.String(), nullable=False, server_default="-"),
        prefixes=["TEMPORARY"],
    )

    def check_migration(connection: sa.Connection) -> None:
        metadata.create_all(connection, checkfirst=False)
        with Operations.context(MigrationContext.configure(connection)):
            connection.execute(
                classification.insert(),
                [
                    {"service_level_objective_text": "-"},
                    {"service_level_objective_text": "Specifieke servicebelofte"},
                    {"service_level_objective_text": default_text},
                ],
            )
            migration.upgrade()
            migration.upgrade()

            texts = sa.select(classification.c.service_level_objective_text).order_by(classification.c.id)
            assert connection.scalars(texts).all() == [
                default_text,
                "Specifieke servicebelofte",
                default_text,
            ]
            assert (
                connection.scalar(
                    classification.insert().values({}).returning(classification.c.service_level_objective_text)
                )
                == default_text
            )

            migration.downgrade()

            assert connection.scalars(texts).all() == [
                default_text,
                "Specifieke servicebelofte",
                default_text,
                default_text,
            ]
            assert (
                connection.scalar(
                    classification.insert().values({}).returning(classification.c.service_level_objective_text)
                )
                == "-"
            )

    connection = await db_session.connection()
    await connection.run_sync(check_migration)


def test_classification_uses_configured_service_level_objective_text(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "mail_melding_confirmation_service_belofte_default", "Ingestelde servicebelofte")

    assert Classification(name="Test").service_level_objective_text == "Ingestelde servicebelofte"
    assert (
        Classification(
            name="Test", service_level_objective_text="Specifieke servicebelofte"
        ).service_level_objective_text
        == "Specifieke servicebelofte"
    )


def _make_classification(name: str, instructions: str | None = None) -> Mock:
    c = Mock()
    c.name = name
    c.instructions = instructions
    return c


@pytest.mark.anyio
async def test_build_classification_prompt_with_instructions() -> None:
    repository = Mock(ClassificationRepository)
    repository.list = AsyncMock(
        return_value=[
            _make_classification("Zwerfvuil", "Meldingen over rondslingerend afval"),
            _make_classification("Straatverlichting", "Kapotte of niet werkende lantaarns"),
        ]
    )

    prompt = await build_classification_prompt(repository)

    assert "- **Zwerfvuil**: Meldingen over rondslingerend afval" in prompt
    assert "- **Straatverlichting**: Kapotte of niet werkende lantaarns" in prompt


@pytest.mark.anyio
async def test_build_classification_prompt_without_instructions() -> None:
    repository = Mock(ClassificationRepository)
    repository.list = AsyncMock(
        return_value=[
            _make_classification("Groenvoorziening"),
        ]
    )

    prompt = await build_classification_prompt(repository)

    assert "- **Groenvoorziening**" in prompt
    assert "- **Groenvoorziening**:" not in prompt


@pytest.mark.anyio
async def test_build_classification_prompt_mixed() -> None:
    repository = Mock(ClassificationRepository)
    repository.list = AsyncMock(
        return_value=[
            _make_classification("Zwerfvuil", "Rondslingerend afval"),
            _make_classification("Groenvoorziening"),
        ]
    )

    prompt = await build_classification_prompt(repository)

    assert "- **Zwerfvuil**: Rondslingerend afval" in prompt
    assert "- **Groenvoorziening**" in prompt
    assert "- **Groenvoorziening**:" not in prompt


@pytest.mark.anyio
async def test_build_dynamic_classification_response_model_accepts_valid_name() -> None:
    repository = Mock(ClassificationRepository)
    repository.list = AsyncMock(
        return_value=[
            _make_classification("Zwerfvuil"),
            _make_classification("Straatverlichting"),
        ]
    )

    model = await build_dynamic_classification_response_model(repository)
    instance = model(classification="Zwerfvuil")

    assert instance.classification == "Zwerfvuil"


@pytest.mark.anyio
async def test_build_dynamic_classification_response_model_rejects_invalid_name() -> None:
    repository = Mock(ClassificationRepository)
    repository.list = AsyncMock(
        return_value=[
            _make_classification("Zwerfvuil"),
            _make_classification("Straatverlichting"),
        ]
    )

    model = await build_dynamic_classification_response_model(repository)

    with pytest.raises(Exception):  # noqa: B017
        model(classification="Onbekend")
