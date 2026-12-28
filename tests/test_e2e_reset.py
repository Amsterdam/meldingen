import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from azure.storage.blob.aio import ContainerClient
from typer.testing import CliRunner

from commands import e2e_reset
from meldingen.config import Settings, settings
from meldingen.models import BaseDBModel


@pytest.mark.anyio
@pytest.mark.parametrize("environment", [None, "", "acc", "prd", "ONT"])
async def test_environment_guard_precedes_external_access(
    environment: str | None, capsys: pytest.CaptureFixture[str]
) -> None:
    with (
        patch.object(e2e_reset, "settings", settings.model_copy(update={"environment": environment})),
        patch.object(e2e_reset, "create_async_engine") as engine,
        patch("commands.e2e_reset.subprocess.run") as seeds,
        pytest.raises(ValueError, match="API_ENVIRONMENT=ont"),
    ):
        await e2e_reset.run_reset()
    engine.assert_not_called()
    seeds.assert_not_called()
    assert capsys.readouterr().out == ""


def test_environment_setting_is_explicit_and_unset_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("API_ENVIRONMENT", raising=False)
    assert Settings().environment is None
    monkeypatch.setenv("API_ENVIRONMENT", "ont")
    assert Settings().environment == "ont"


@pytest.mark.parametrize("arguments", [[], ["--confirm", "RESET-ACC"]])
def test_cli_requires_explicit_confirmation(arguments: list[str]) -> None:
    with patch.object(e2e_reset, "run_reset") as run:
        result = CliRunner().invoke(e2e_reset.app, arguments)
    assert result.exit_code != 0
    run.assert_not_called()


@pytest.mark.parametrize("fails", [False, True])
def test_management_command_reports_success_only_after_reset_finishes(fails: bool) -> None:
    from main import app

    with patch.object(e2e_reset, "run_reset", new_callable=AsyncMock) as run:
        if fails:
            run.side_effect = subprocess.CalledProcessError(1, "standard seeds")
        help_result = CliRunner().invoke(app, ["--help"])
        assert help_result.exit_code == 0, help_result.output
        assert "e2e-reset" in help_result.output
        run.assert_not_called()
        result = CliRunner().invoke(app, ["e2e-reset", "--confirm", "RESET-O"])
    assert (result.exit_code == 0) is not fails
    assert ("standard seeds restored" in result.output.lower()) is not fails
    run.assert_awaited_once_with()


@pytest.mark.anyio
@pytest.mark.parametrize("failure", [None, "truncate", "commit", "seed"])
async def test_reset_commits_application_truncate_before_standard_seeds_without_storage_access(
    failure: str | None, capsys: pytest.CaptureFixture[str]
) -> None:
    connection = MagicMock()
    connection.execute = AsyncMock()
    engine = MagicMock()
    engine.dispose = AsyncMock()
    engine.begin.return_value.__aenter__.return_value = connection
    if failure == "truncate":
        connection.execute.side_effect = RuntimeError("truncate failed")
    progress: list[str] = []

    def commit(*args: object) -> None:
        progress.extend(capsys.readouterr().out.splitlines())
        assert progress == ["Truncating application tables..."]
        if failure == "commit":
            raise RuntimeError("commit failed")

    if failure != "truncate":
        engine.begin.return_value.__aexit__.side_effect = commit

    def standard_seeds(*args: object, **kwargs: object) -> None:
        engine.begin.return_value.__aexit__.assert_awaited_once_with(None, None, None)
        engine.dispose.assert_awaited_once()
        progress.extend(capsys.readouterr().out.splitlines())
        assert progress[-2:] == [
            "Application tables truncated; transaction committed.",
            "Restoring standard seed data...",
        ]
        if failure == "seed":
            raise subprocess.CalledProcessError(1, "standard seeds")

    with (
        patch.object(e2e_reset, "settings", settings.model_copy(update={"environment": "ont"})),
        patch.object(e2e_reset, "create_async_engine", return_value=engine),
        patch("commands.e2e_reset.subprocess.run", side_effect=standard_seeds) as seeds,
        patch.object(ContainerClient, "from_connection_string") as storage,
    ):
        if failure:
            with pytest.raises((RuntimeError, subprocess.CalledProcessError)):
                await e2e_reset.run_reset()
        else:
            await e2e_reset.run_reset()
    progress.extend(capsys.readouterr().out.splitlines())
    if failure in ("truncate", "commit"):
        assert progress == ["Truncating application tables..."]
    elif failure == "seed":
        assert "Standard seed data restored." not in progress
    else:
        assert progress[-1] == "Standard seed data restored."
    connection.execute.assert_awaited_once()
    sql = str(connection.execute.await_args.args[0])
    tables = ", ".join(f'public."{name}"' for name in sorted(BaseDBModel.metadata.tables))
    assert sql == f"TRUNCATE TABLE {tables} RESTART IDENTITY"
    assert "CASCADE" not in sql
    assert "alembic_version" not in sql
    assert "spatial_ref_sys" not in sql
    if failure not in ("truncate", "commit"):
        seeds.assert_called_once_with(
            ["bash", str(e2e_reset.ROOT / "meldingen-entrypoint.sh"), "--seed-only", sys.executable],
            cwd=e2e_reset.ROOT,
            check=True,
        )
    else:
        seeds.assert_not_called()
    engine.dispose.assert_awaited_once()
    storage.assert_not_called()


@pytest.mark.parametrize("seed_only", [False, True])
@pytest.mark.parametrize("fail", [False, True])
def test_shared_seed_sequence_skips_storage_and_stops_on_failure_only_for_reset(
    tmp_path: Path, seed_only: bool, fail: bool
) -> None:
    trace = tmp_path / "commands.jsonl"
    stub = (
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "from pathlib import Path\n"
        "with open(os.environ['SEED_TRACE'], 'a') as trace:\n"
        "    trace.write(json.dumps([Path(sys.argv[0]).name, *sys.argv[1:]]) + '\\n')\n"
        "sys.exit(1 if os.environ.get('SEED_FAIL') == 'true' and 'labels' in sys.argv else 0)\n"
    )
    for name in ("python", "alembic", "fastapi"):
        executable = tmp_path / name
        executable.write_text(stub)
        executable.chmod(0o755)
    result = subprocess.run(
        [
            "bash",
            str(e2e_reset.ROOT / "meldingen-entrypoint.sh"),
            *(["--seed-only", str(tmp_path / "python")] if seed_only else ["fastapi"]),
        ],
        cwd=e2e_reset.ROOT,
        env=os.environ
        | {
            "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
            "SEED_TRACE": str(trace),
            "SEED_FAIL": str(fail).lower(),
        },
        capture_output=True,
        text=True,
        check=False,
    )
    commands = [json.loads(line) for line in trace.read_text().splitlines()]
    seed_commands = [args[2] for args in commands if args[0] == "python"]
    expected = ["users", "users", "static-forms", "asset_types", "labels", "sources", "seed", "classifications"]
    if not seed_only:
        expected.insert(3, "azure")
    assert seed_commands == (expected[:5] if seed_only and fail else expected)
    assert [args[1:] for args in commands if args[0] == "python" and args[2] == "users"] == [
        ["main.py", "users", "add", "user@example.com"],
        ["main.py", "users", "add", "user2@example.com"],
    ]
    assert result.returncode == (1 if seed_only and fail else 0)
    assert any(args[0] == "alembic" for args in commands) is not seed_only
    assert any(args[0] == "fastapi" for args in commands) is not seed_only
    if fail:
        assert "Standard seed command failed" in result.stderr
