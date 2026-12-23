import asyncio
import json
import os
import sys
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from dotenv import dotenv_values
from sqlalchemy import insert, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from commands.e2e_reset import ROOT
from commands.labels import initial_labels
from commands.sources import initial_source_names
from meldingen.config import Settings, settings
from meldingen.models import AssetType, Classification, Label, Melding, Source, StaticForm, User


@pytest.fixture
async def isolated_reset_database() -> AsyncIterator[str]:
    """Requires CREATEDB and PostGIS on the configured test server; never resets its shared database."""
    test_url = make_url(str(settings.test_database_dsn))
    app_url = make_url(str(settings.database_dsn))
    assert test_url.database and "test" in test_url.database.lower(), (
        "Configure API_TEST_DATABASE_DSN for a test server"
    )
    assert (test_url.host, test_url.port, test_url.database) != (app_url.host, app_url.port, app_url.database), (
        "API_TEST_DATABASE_DSN must not point at the application database"
    )
    name = f"reset_test_{uuid4().hex}"
    admin = create_async_engine(test_url, isolation_level="AUTOCOMMIT", connect_args={"timeout": 5})
    try:
        async with admin.connect() as connection:
            await connection.execute(text(f'CREATE DATABASE "{name}" TEMPLATE template0'))
        try:
            yield test_url.set(database=name).render_as_string(hide_password=False)
        finally:
            async with admin.connect() as connection:
                await connection.execute(text(f'DROP DATABASE "{name}"'))
    finally:
        await admin.dispose()


@pytest.mark.anyio
async def test_reset_restores_standard_seeds_in_isolated_migrated_database(isolated_reset_database: str) -> None:
    seed_file = ROOT / "seed" / "examples" / "classifications.json"
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("API_")}
    env.update({key: value for key, value in dotenv_values(ROOT / ".env.example").items() if value is not None})
    env.update(
        API_ENVIRONMENT="ont",
        API_DATABASE_DSN=isolated_reset_database,
        API_TEST_DATABASE_DSN=isolated_reset_database,
        API_SEED_FILE_CLASSIFICATIONS=str(seed_file),
    )
    env.setdefault(
        "API_LLM_FALLBACK_CLASSIFICATION_NAME", str(Settings.model_fields["llm_fallback_classification_name"].default)
    )

    async def command(*arguments: str) -> None:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            *arguments,
            cwd=ROOT,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        output, _ = await process.communicate()
        assert process.returncode == 0, output.decode(errors="replace")

    engine = create_async_engine(isolated_reset_database)
    try:
        async with engine.begin() as connection:
            await connection.execute(text("CREATE EXTENSION postgis"))
        await command("-m", "alembic", "upgrade", "head")

        async with AsyncSession(engine) as session:
            classification = Classification(name="stale reset witness")
            classification.id = 9000
            melding = Melding(text="stale reset witness", classification=classification)
            melding.id = 9000
            melding.public_id = "reset-witness"
            user = User(username="stale@example.invalid", email="stale@example.invalid")
            user.id = 9000
            session.add_all([classification, melding, user])
            await session.flush()
            for table in ("classification", "melding", "user"):
                await session.execute(
                    text("SELECT setval(pg_get_serial_sequence(:table, 'id'), 9000)"),
                    {"table": f'public."{table}"'},
                )
            await session.commit()

        async with engine.connect() as connection:
            revisions = (await connection.execute(text("SELECT version_num FROM alembic_version"))).scalars().all()
            spatial_rows = (await connection.execute(text("SELECT * FROM spatial_ref_sys ORDER BY srid"))).all()
            assert revisions and spatial_rows
            postgis_version = await connection.scalar(text("SELECT postgis_full_version()"))
            postgis_objects = text(
                "SELECT 'spatial_ref_sys'::regclass::oid, 'geometry'::regtype::oid, "
                "(SELECT oid FROM pg_extension WHERE extname = 'postgis')"
            )
            object_ids = (await connection.execute(postgis_objects)).one()

        # Both the CLI and its real seed subprocesses inherit only sample settings and this database's DSNs.
        await command("main.py", "e2e-reset", "--confirm", "RESET-O")

        async with engine.begin() as connection:
            assert (await connection.execute(select(Melding.id))).all() == []
            assert [
                tuple(row) for row in (await connection.execute(select(User.id, User.email).order_by(User.id))).all()
            ] == [
                (1, "user@example.com"),
                (2, "user2@example.com"),
            ]
            assert set((await connection.execute(select(StaticForm.type))).scalars()) == {
                "primary",
                "attachments",
                "contact",
            }
            assert [tuple(row) for row in (await connection.execute(select(AssetType.id, AssetType.name))).all()] == [
                (1, "container")
            ]
            assert set((await connection.execute(select(Label.name))).scalars()) == {
                label.name for label in initial_labels
            }
            assert set((await connection.execute(select(Source.name))).scalars()) == set(initial_source_names)
            expected_names = {item["name"] for item in json.loads(seed_file.read_text())}
            expected_names.add(env["API_LLM_FALLBACK_CLASSIFICATION_NAME"])
            assert set((await connection.execute(select(Classification.name))).scalars()) == expected_names
            assert await connection.scalar(text("SELECT min(id) FROM classification")) == 1
            assert (
                await connection.scalar(
                    insert(Melding).values(text="identity witness", public_id="identity-witness").returning(Melding.id)
                )
                == 1
            )
            assert (
                await connection.execute(text("SELECT version_num FROM alembic_version"))
            ).scalars().all() == revisions
            assert (await connection.execute(text("SELECT * FROM spatial_ref_sys ORDER BY srid"))).all() == spatial_rows
            assert await connection.scalar(text("SELECT postgis_full_version()")) == postgis_version
            assert (await connection.execute(postgis_objects)).one() == object_ids
    finally:
        await engine.dispose()
