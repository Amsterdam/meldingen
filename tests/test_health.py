import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from meldingen.main import app, get_application


@pytest.mark.parametrize("application", [app, get_application()], ids=["production", "factory"])
def test_health_after_startup(application: FastAPI) -> None:
    with TestClient(application) as client:
        response = client.get("/status/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
