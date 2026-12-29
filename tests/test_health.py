import asyncio
from time import monotonic
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection

from meldingen.config import Settings, settings
from meldingen.main import add_custom_open_api_scheme


@pytest.mark.parametrize("build_id", [None, "", "12345", "release-abc123"])
def test_health_after_startup(app: FastAPI, monkeypatch: pytest.MonkeyPatch, build_id: str | None) -> None:
    if build_id is None:
        monkeypatch.delenv("API_BUILD_ID", raising=False)
    else:
        monkeypatch.setenv("API_BUILD_ID", build_id)
    monkeypatch.setattr(settings, "build_id", Settings().build_id)

    with TestClient(app) as client:
        response = client.get(app.url_path_for("health"))

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "buildID": build_id or ""}


@pytest.mark.anyio
async def test_ready_after_startup(app: FastAPI, client: AsyncClient) -> None:
    response = await client.get(app.url_path_for("ready"))

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.anyio
async def test_ready_after_startup_fail_test(app: FastAPI, client: AsyncClient) -> None:
    response = await client.get(app.url_path_for("ready"))

    assert response.status_code == 200
    assert response.json() == {"status": "blipblap"}


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("phase", "error"),
    [
        ("connect", OSError("Connection refused")),
        ("connect", SQLAlchemyError("Pool exhausted")),
        ("query", SQLAlchemyError("Database unavailable")),
    ],
)
async def test_ready_database_failure(app: FastAPI, client: AsyncClient, phase: str, error: Exception) -> None:
    method = "start" if phase == "connect" else "execute"
    with patch.object(AsyncConnection, method, side_effect=error) as operation:
        response = await client.get(app.url_path_for("ready"))
        health_response = await client.get(app.url_path_for("health"))

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert health_response.status_code == 200
    operation.assert_awaited_once()


@pytest.mark.anyio
@pytest.mark.parametrize("phase", ["connect", "query"])
async def test_ready_database_timeout(app: FastAPI, client: AsyncClient, phase: str) -> None:
    async def slow_operation(*args: object, **kwargs: object) -> None:
        await asyncio.sleep(10)

    method = "start" if phase == "connect" else "execute"
    with patch.object(AsyncConnection, method, side_effect=slow_operation) as operation:
        start = monotonic()
        response = await client.get(app.url_path_for("ready"))
        elapsed = monotonic() - start

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert elapsed < 5
    operation.assert_awaited_once()


@pytest.mark.parametrize("route_name", ["health", "ready"])
def test_status_endpoints_do_not_require_authentication(app: FastAPI, route_name: str) -> None:
    add_custom_open_api_scheme(app)

    operation = app.openapi()["paths"][app.url_path_for(route_name)]["get"]

    assert operation["security"] == []
