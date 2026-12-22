import asyncio
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.status import HTTP_503_SERVICE_UNAVAILABLE

from meldingen.config import settings
from meldingen.dependencies import database_engine

router = APIRouter()


@router.get("/robots.txt", response_class=PlainTextResponse, include_in_schema=False, name="static:robots")
def robots() -> str:
    data = """User-agent: *\nDisallow: /"""
    return data


@router.get("/status/health", tags=["status"], openapi_extra={"security": []})
async def health() -> dict[str, str]:
    # Liveness probe for restart decisions; deliberately independent of the database.
    return {"status": "ok", "buildID": settings.build_id}


@router.get(
    "/status/ready",
    tags=["status"],
    openapi_extra={"security": []},
    responses={HTTP_503_SERVICE_UNAVAILABLE: {"description": "Database unavailable"}},
)
async def ready(engine: Annotated[AsyncEngine, Depends(database_engine)]) -> dict[str, str]:
    # Readiness probe for traffic routing; checks database access within two seconds.
    try:
        async with asyncio.timeout(2):
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError) as exc:
        logging.getLogger(__name__).warning("Database readiness check failed", exc_info=True)
        raise HTTPException(status_code=HTTP_503_SERVICE_UNAVAILABLE, detail="Database unavailable") from exc
    return {"status": "ok"}
