import asyncio
from time import monotonic
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection


def test_health_after_startup(app: FastAPI) -> None:
    with TestClient(app) as client:
        response = client.get("/status/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.anyio
async def test_ready_after_startup(client: AsyncClient) -> None:
    response = await client.get("/status/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("phase", "error"),
    [
        ("connect", OSError("Connection refused")),
        ("connect", SQLAlchemyError("Pool exhausted")),
        ("query", SQLAlchemyError("Database unavailable")),
    ],
)
async def test_ready_database_failure(client: AsyncClient, phase: str, error: Exception) -> None:
    method = "start" if phase == "connect" else "execute"
    with patch.object(AsyncConnection, method, side_effect=error) as operation:
        response = await client.get("/status/ready")
        health_response = await client.get("/status/health")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert health_response.status_code == 200
    operation.assert_awaited_once()


@pytest.mark.anyio
@pytest.mark.parametrize("phase", ["connect", "query"])
async def test_ready_database_timeout(client: AsyncClient, phase: str) -> None:
    async def slow_operation(*args: object, **kwargs: object) -> None:
        await asyncio.sleep(10)

    method = "start" if phase == "connect" else "execute"
    with patch.object(AsyncConnection, method, side_effect=slow_operation) as operation:
        start = monotonic()
        response = await client.get("/status/ready")
        elapsed = monotonic() - start

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert elapsed < 5
    operation.assert_awaited_once()
