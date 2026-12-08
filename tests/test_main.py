import logging

import pytest

from meldingen.config import settings
from meldingen.main import register_log_filter


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/status/health", False),
        ("/status/ready", False),
        ("/custom-probe", False),
        ("/melding", True),
        ("/status/health/details", True),
    ],
)
def test_register_log_filter(monkeypatch: pytest.MonkeyPatch, path: str, expected: bool) -> None:
    monkeypatch.setattr(
        settings,
        "exclude_endpoints_from_request_logs",
        [*settings.exclude_endpoints_from_request_logs, "/custom-probe"],
    )
    logger = logging.getLogger("uvicorn.access")
    monkeypatch.setattr(logger, "filters", [])
    register_log_filter()
    record = logging.LogRecord(
        name="uvicorn.access",
        level=logging.INFO,
        pathname=__file__,
        lineno=0,
        msg='%s - "%s %s HTTP/%s" %d',
        args=("127.0.0.1:12345", "GET", path, "1.1", 200),
        exc_info=None,
    )

    assert bool(logger.filter(record)) is expected
