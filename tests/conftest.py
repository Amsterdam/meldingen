import contextlib
import logging
import os
from collections.abc import AsyncGenerator, AsyncIterator, Iterator
from typing import Any, cast
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from _pytest.tmpdir import TempPathFactory
from asgi_lifespan import LifespanManager
from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob.aio import ContainerClient
from fastapi import FastAPI
from filelock import FileLock
from httpx import ASGITransport, AsyncClient
from mailpit.client.api import API as MailpitAPI
from meldingen_core.malware import BaseMalwareScanner
from pdok_api_client.api.locatieserver_api import LocatieserverApi as PDOKApiInstance
from pytest import FixtureRequest
from pytest_alembic.config import Config as PytestAlembicConfig
from sqlalchemy import NullPool
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.compiler import DDLCompiler
from sqlalchemy.sql.ddl import DropTable

from meldingen.config import settings
from meldingen.database import DatabaseSessionManager as BaseDatabaseSessionManager
from meldingen.dependencies import (
    address_api_instance,
    azure_container_client,
    database_engine,
    database_session,
    database_session_manager,
    malware_scanner,
    public_id_generator,
    sql_echo_value,
    wfs_provider_validator,
)
from meldingen.generators import PublicIdGenerator
from meldingen.main import get_application
from meldingen.models import BaseDBModel, User

TEST_DATABASE_URL: str = str(settings.test_database_dsn)

_NOISY_LOGGERS = (
    "asyncio",
    "httpcore",
    "httpcore.connection",
    "httpcore.http11",
    "httpx",
    "openai",
    "mailpit_client",
    "opentelemetry",
    "openai._base_client",
    "pytest_bdd",
    "azure",
)

for _logger_name in _NOISY_LOGGERS:
    logging.getLogger(_logger_name).setLevel(logging.WARNING)


# mailpit-api-client does not provide typing metadata.
class JsonMailpitAPI(MailpitAPI):  # type: ignore[misc]
    # mailpit-api-client 1.0.0 sends form data, but Mailpit expects JSON.
    def delete_messages(self, ids: list[str]) -> None:
        response = httpx.request(
            "DELETE",
            f"{self.mailpit_url}/{self.MESSAGES_ENDPOINT}",
            json={"IDs": ids},
            timeout=self.timeout,
        )
        self.last_response = response
        response.raise_for_status()


@pytest.fixture(scope="session")
def mailpit_api(request: FixtureRequest) -> Iterator[JsonMailpitAPI]:
    url = getattr(request, "param", os.environ.get("TEST_MAILPIT_URL", "http://mailpit:8025"))
    api = JsonMailpitAPI(url)
    yield api
    messages = api.get_messages()
    api.delete_messages([message.id for message in messages.messages])


@pytest.fixture
def alembic_config() -> PytestAlembicConfig:
    """Override this fixture to configure the exact alembic context setup required."""
    return PytestAlembicConfig()


@pytest.fixture
def alembic_engine() -> AsyncEngine:
    """Override this fixture to provide pytest-alembic powered tests with a database handle."""
    return create_async_engine(TEST_DATABASE_URL, isolation_level="AUTOCOMMIT")


@compiles(DropTable, "postgresql")
def _compile_drop_table(element: DropTable, compiler: DDLCompiler) -> str:
    # visit_drop_table's type cannot be properly inferred, hence the cast to str.
    return cast(str, compiler.visit_drop_table(element)) + " CASCADE"


async def setup_database(db_engine: AsyncEngine) -> None:
    async with db_engine.begin() as conn:
        await conn.run_sync(BaseDBModel.metadata.drop_all)
    async with db_engine.begin() as conn:
        await conn.run_sync(BaseDBModel.metadata.create_all)


@pytest.fixture(scope="session")
async def test_database(
    anyio_backend: str, db_engine: AsyncEngine, worker_id: str, tmp_path_factory: TempPathFactory
) -> None:
    """Based on example:
    https://pytest-xdist.readthedocs.io/en/stable/how-to.html#making-session-scoped-fixtures-execute-only-once"""

    if worker_id == "master":
        await setup_database(db_engine)
        return

    root_tmp_dir = tmp_path_factory.getbasetemp().parent
    file_path = root_tmp_dir / "test.db"
    with FileLock(str(file_path) + ".lock"):
        if file_path.is_file():
            return

        await setup_database(db_engine)
        file_path.write_text("created")


@pytest.fixture
def user_username(request: FixtureRequest) -> str:
    """Fixture providing a username."""

    if hasattr(request, "param"):
        return str(request.param)
    else:
        return "meldingen_user"


@pytest.fixture
def user_email(request: FixtureRequest) -> str:
    """Fixture providing a email."""

    if hasattr(request, "param"):
        return str(request.param)
    else:
        return "user@example.com"


@pytest.fixture
async def user(db_session: AsyncSession, user_username: str, user_email: str) -> User:
    user = User(username=user_username, email=user_email)

    db_session.add(user)
    await db_session.commit()

    return user


@pytest.fixture
async def users(db_session: AsyncSession) -> list[User]:
    """Fixture providing a list test user instances."""

    users = []
    for n in range(10):
        user = User(username=f"test_user_{n}", email=f"test_email_{n}@example.com")

        db_session.add(user)
        users.append(user)

    await db_session.commit()

    return users


@pytest.fixture
def app() -> FastAPI:
    return get_application()


@pytest.fixture
async def client(app: FastAPI, test_database: None, override_dependencies: None) -> AsyncGenerator[AsyncClient]:
    async with (
        LifespanManager(app),
        AsyncClient(
            transport=ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://testserver",
            headers={"Content-Type": "application/json"},
        ) as client,
    ):
        yield client


@pytest.fixture(scope="session")
def db_engine() -> AsyncEngine:
    return create_async_engine(TEST_DATABASE_URL, echo=sql_echo_value(), poolclass=NullPool)


class DatabaseSessionManager(BaseDatabaseSessionManager):
    _engine: AsyncEngine

    def __init__(self, engine: AsyncEngine):
        self._engine = engine

    @contextlib.asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        connection = await self._engine.connect()
        transaction = await connection.begin()
        sessionmaker = async_sessionmaker(
            autocommit=False, bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        session = sessionmaker()
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
            await transaction.rollback()
            await connection.close()


@pytest.fixture
def db_manager(db_engine: AsyncEngine) -> DatabaseSessionManager:
    return DatabaseSessionManager(db_engine)


@pytest.fixture
async def db_session(db_manager: DatabaseSessionManager) -> AsyncIterator[AsyncSession]:
    async with db_manager.session() as session:
        try:
            await session.begin()
            yield session
        finally:
            await session.rollback()


@pytest.fixture
async def override_dependencies(
    app: FastAPI, db_engine: AsyncEngine, db_manager: DatabaseSessionManager, db_session: AsyncSession
) -> AsyncIterator[None]:

    async def db_session_override() -> AsyncIterator[AsyncSession]:
        yield db_session

    def db_engine_override() -> AsyncEngine:
        return db_engine

    def db_manager_override() -> DatabaseSessionManager:
        return db_manager

    async def noop_validate(asset_type: Any) -> None:
        pass

    def mock_wfs_validator() -> Any:
        return noop_validate

    app.dependency_overrides.update(
        {
            database_session: db_session_override,
            database_engine: db_engine_override,
            database_session_manager: db_manager_override,
            wfs_provider_validator: mock_wfs_validator,
        }
    )

    yield

    app.dependency_overrides.clear()


async def init_storage(client: ContainerClient) -> None:
    try:
        await client.delete_container()
    except ResourceNotFoundError:
        """No need to delete the container if it does not exist."""

    await client.create_container()


@pytest.fixture
async def container_client(tmp_path_factory: TempPathFactory, worker_id: str) -> AsyncIterator[ContainerClient]:
    """Based on example:
    https://pytest-xdist.readthedocs.io/en/stable/how-to.html#making-session-scoped-fixtures-execute-only-once"""

    client = ContainerClient.from_connection_string(
        settings.azure_storage_connection_string, settings.azure_storage_container
    )

    async with client:
        if worker_id == "master":
            await init_storage(client)

        root_tmp_dir = tmp_path_factory.getbasetemp().parent
        file_path = root_tmp_dir / "test.storage"
        with FileLock(str(file_path) + ".lock"):
            if not file_path.is_file():
                await init_storage(client)
                file_path.write_text("inited")

            yield client


@pytest.fixture
def azure_container_client_override(app: FastAPI, container_client: ContainerClient) -> None:
    async def get_azure_container_client() -> AsyncIterator[ContainerClient]:
        yield container_client

    # In some case a coroutine is passed here instead of an FastAPI object, causing the test to fail
    if isinstance(app, FastAPI):
        app.dependency_overrides[azure_container_client] = get_azure_container_client


@pytest.fixture
def malware_scanner_override(app: FastAPI) -> None:
    scanner = AsyncMock(BaseMalwareScanner)

    def test_malware_scanner() -> BaseMalwareScanner:
        return scanner

    app.dependency_overrides[malware_scanner] = test_malware_scanner


@pytest.fixture
def public_id_generator_override(app: FastAPI) -> None:
    generator = Mock(PublicIdGenerator)
    generator.side_effect = ["PUBMEL", "MELPUB"]

    def test_public_id_generator() -> PublicIdGenerator:
        return generator

    app.dependency_overrides[public_id_generator] = test_public_id_generator


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def address_api_mock_data(request: FixtureRequest) -> dict[str, Any]:
    if hasattr(request, "param"):
        return dict(request.param)
    else:
        return {
            "response": {
                "num_found": 1,
                "docs": [
                    {
                        "straatnaam": "Amstel",
                        "huisnummer": 1,
                        "huisletter": "B",
                        "postcode": "1011PN",
                        "woonplaatsnaam": "Amsterdam",
                    }
                ],
            }
        }


@pytest.fixture
def address_api_client_override(app: FastAPI, address_api_mock_data: dict[str, Any]) -> None:
    """Prevent unnecessary calls to external address API"""

    api = Mock(PDOKApiInstance)
    api.reverse_geocoder.return_value = address_api_mock_data

    def test_address_api() -> PDOKApiInstance:
        return api

    app.dependency_overrides[address_api_instance] = test_address_api


@pytest.fixture
def enable_wfs_validation(app: FastAPI) -> None:
    """Remove the validation mock so real WFS validation runs."""
    if wfs_provider_validator in app.dependency_overrides:
        del app.dependency_overrides[wfs_provider_validator]
