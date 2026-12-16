import asyncio
import subprocess
import sys
from pathlib import Path
from typing import Annotated

import typer
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from meldingen.config import settings
from meldingen.models import BaseDBModel

app = typer.Typer(pretty_exceptions_enable=False)
ROOT = Path(__file__).resolve().parents[1]


async def run_reset() -> None:
    if settings.environment != "ont":
        raise ValueError("E2E reset requires API_ENVIRONMENT=ont")
    engine = create_async_engine(str(settings.database_dsn), hide_parameters=True)
    try:
        typer.echo("Truncating application tables...")
        async with engine.begin() as connection:
            tables = ", ".join(f'public."{name}"' for name in sorted(BaseDBModel.metadata.tables))
            await connection.execute(text(f"TRUNCATE TABLE {tables} RESTART IDENTITY"))
        typer.echo("Application tables truncated; transaction committed.")
    finally:
        await engine.dispose()
    # Standard seed commands commit through their own connections, after truncation releases its locks.
    typer.echo("Restoring standard seed data...")
    await asyncio.to_thread(
        subprocess.run,
        ["bash", str(ROOT / "meldingen-entrypoint.sh"), "--seed-only", sys.executable],
        cwd=ROOT,
        check=True,
    )
    typer.echo("Standard seed data restored.")


@app.command("e2e-reset", help="Truncate ONT application tables and restore the existing standard database seeds.")
def reset(
    confirm: Annotated[str, typer.Option(help="Must be RESET-O; this destroys O application database records.")],
) -> None:
    if confirm != "RESET-O":
        raise typer.BadParameter("Requires --confirm RESET-O")
    asyncio.run(run_reset())
    typer.echo("O application database reset; standard seeds restored. Uploaded files were not deleted.")


if __name__ == "__main__":
    app()
