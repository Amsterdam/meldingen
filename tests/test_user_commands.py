from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, Mock, patch

import pytest
import typer
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from typer.testing import CliRunner

from commands import users
from meldingen.models import Group, User
from meldingen.repositories import GroupRepository, UserRepository


@pytest.fixture
def user_repository(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    session = AsyncMock(AsyncSession)
    repository = AsyncMock(UserRepository)

    async def sessions(manager: object) -> AsyncIterator[AsyncSession]:
        yield session

    monkeypatch.setattr(users, "database_engine", Mock())
    monkeypatch.setattr(users, "database_session_manager", Mock())
    monkeypatch.setattr(users, "database_session", sessions)
    monkeypatch.setattr(users, "UserRepository", Mock(return_value=repository))
    return repository


@pytest.mark.anyio
async def test_add_user(user_repository: AsyncMock) -> None:
    await users.async_add_user("test@example.com")

    user_repository.save.assert_awaited_once()
    user = user_repository.save.await_args.args[0]
    assert user.email == "test@example.com"
    assert user.username == "test@example.com"


@pytest.mark.anyio
async def test_add_duplicate_user_reports_error(user_repository: AsyncMock, capsys: pytest.CaptureFixture[str]) -> None:
    user_repository.save.side_effect = IntegrityError("insert", {}, Exception("duplicate"))

    with pytest.raises(typer.Exit):
        await users.async_add_user("test@example.com")

    assert "User already exists!" in capsys.readouterr().out


@pytest.mark.anyio
async def test_add_user_to_group(user_repository: AsyncMock) -> None:
    user = User(username="test@example.com", email="test@example.com")
    group = Group(name="Inspectors")
    user_repository.find_by_email.return_value = user
    group_repository = AsyncMock(GroupRepository)
    group_repository.find_by_name.return_value = group

    with patch.object(users, "GroupRepository", return_value=group_repository):
        await users.async_add_user_to_group(user.email, group.name)

    user_repository.find_by_email.assert_awaited_once_with(user.email)
    group_repository.find_by_name.assert_awaited_once_with(group.name)
    assert user.groups == [group]
    user_repository.save.assert_awaited_once_with(user)


@pytest.mark.parametrize(
    "arguments,method,expected",
    [
        (["add", "test@example.com"], "async_add_user", ("test@example.com",)),
        (
            ["add-to-group", "test@example.com", "Inspectors"],
            "async_add_user_to_group",
            ("test@example.com", "Inspectors"),
        ),
    ],
)
def test_user_command(arguments: list[str], method: str, expected: tuple[str, ...]) -> None:
    with patch.object(users, method, new_callable=AsyncMock) as action:
        result = CliRunner().invoke(users.app, arguments)

    assert result.exit_code == 0, result.output
    action.assert_awaited_once_with(*expected)
