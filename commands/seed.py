import asyncio
import json

import typer
from rich import print
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import Insert, insert
from sqlalchemy.ext.asyncio import AsyncSession

from meldingen.config import settings
from meldingen.dependencies import database_engine, database_session, database_session_manager
from meldingen.models import Classification
from meldingen.schemas.input import ClassificationCreateInput

app = typer.Typer()

# Default seed file location.
# Seed files are not included by default and must be provided at deploy time,
# for example via a mounted volume or by copying them into the container
# before seeding runs. If you use a custom path, set it via the env var or
# command-line option.
SEED_FILE_CLASSIFICATIONS: str = "./seed/classifications.json"


@app.command()
def seed(
    dry_run: bool = False,
    file_path_classifications: str = typer.Option(
        SEED_FILE_CLASSIFICATIONS, "--seed-file-classifications", envvar="API_SEED_FILE_CLASSIFICATIONS"
    ),
) -> None:

    asyncio.run(async_seed_classification_from_file(file_path_classifications, dry_run))


def build_classification_insert(values: list[dict[str, str | None]]) -> Insert:
    """Build the insert-if-missing statement for the given classification values.

    On a conflicting ``name`` nothing happens: the existing classification (including its
    ``instructions``, ``asset_type`` and ``form``) is left untouched. The conflict target
    matches the partial unique index on active (non-deleted) classifications.
    """
    stmt = insert(Classification).values(values)
    return stmt.on_conflict_do_nothing(index_elements=["name"], index_where=Classification.deleted_at.is_(None))


async def insert_missing_classifications(
    session: AsyncSession, values: list[dict[str, str | None]], dry_run: bool
) -> tuple[int, int]:
    """Insert classifications whose ``name`` is not yet present, and return (created, skipped).

    Existing classifications are never modified or deleted — if a ``name`` already exists it is
    left exactly as-is. When ``dry_run`` is True the counts are computed but nothing is written.
    """
    result = await session.execute(select(Classification.name))
    existing = {name for (name,) in result.all()}

    to_create = [value for value in values if value["name"] not in existing]
    created = len(to_create)
    skipped = len(values) - created

    if not dry_run and to_create:
        await session.execute(build_classification_insert(to_create))
        await session.commit()

    return created, skipped


def load_classification_values(file_path: str) -> list[dict[str, str | None]]:
    """Read classification values, replacing missing or legacy service text with the configured default."""
    try:
        with open(file_path) as f:
            data = json.load(f)
    except FileNotFoundError:
        print("🟡 - Seeding of classifications aborted: no seed file found. ")
        raise typer.Exit

    if not isinstance(data, list):
        print(f"🔴 - Invalid data format in {file_path}. Expected a list of classifications.")
        raise typer.Exit

    values: list[dict[str, str | None]] = []
    for item in data:
        if item.get("service_level_objective_text", "-") == "-":
            item["service_level_objective_text"] = settings.mail_melding_confirmation_service_belofte_default
        input = dict(ClassificationCreateInput(**item))
        input["asset_type_id"] = input.pop("asset_type")
        values.append({key: value for key, value in input.items() if value is not None})
    return values


async def async_seed_classification_from_file(file_path: str, dry_run: bool) -> None:
    """Idempotently seed classifications from the seed file.

    Classifications are matched by their unique ``name``: entries whose name is not yet in the
    database are inserted, and entries that already exist are left untouched (never updated,
    never deleted). This makes the command safe to run on every startup regardless of which
    classifications are already present.
    """
    values = load_classification_values(file_path)

    async for session in database_session(database_session_manager(database_engine())):
        created, skipped = await insert_missing_classifications(session, values, dry_run)

        verb = "would have seeded" if dry_run else "seeded"
        prefix = "Dry run - " if dry_run else "Success - "
        print(
            f"🟢 - {prefix}{verb} {len(values)} classifications from {file_path} "
            f"(created {created}, skipped {skipped} already present)."
        )


if __name__ == "__main__":
    app()
