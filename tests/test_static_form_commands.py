from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, Mock, patch

import pytest
from jsonlogic.resolving import DotReferenceParser
from sqlalchemy.ext.asyncio import AsyncSession
from typer.testing import CliRunner

from commands import static_forms
from meldingen.jsonlogic import JSONLogicValidationException, JSONLogicValidator
from meldingen.models import StaticFormTypeEnum
from meldingen.repositories import StaticFormRepository


@pytest.mark.anyio
@pytest.mark.parametrize(
    "existing_types",
    [
        [],
        [StaticFormTypeEnum.primary],
        list(StaticFormTypeEnum),
    ],
)
async def test_create_static_forms_preserves_existing_forms(existing_types: list[StaticFormTypeEnum]) -> None:
    session = AsyncMock(AsyncSession)
    repository = AsyncMock(StaticFormRepository)
    repository.list.return_value = [Mock(type=form_type) for form_type in existing_types]

    async def sessions(manager: object) -> AsyncIterator[AsyncSession]:
        yield session

    with (
        patch.object(static_forms, "database_engine"),
        patch.object(static_forms, "database_session_manager"),
        patch.object(static_forms, "database_session", sessions),
        patch.object(static_forms, "StaticFormRepository", return_value=repository),
    ):
        await static_forms.async_create_static_forms()

    created_forms = [call.args[0] for call in repository.save.await_args_list]
    expected_types = set(StaticFormTypeEnum) - set(existing_types)
    assert {form.type for form in created_forms} == expected_types
    assert len(created_forms) == len(expected_types)
    for form in created_forms:
        assert form.components
        if form.type == StaticFormTypeEnum.contact:
            assert [component.key for component in form.components] == ["email-input", "tel-input"]
            assert all(not component.required for component in form.components)


@pytest.mark.anyio
async def test_primary_form_enforces_melding_text_length() -> None:
    repository = AsyncMock(StaticFormRepository)

    await static_forms.create_primary_form(repository)

    form = repository.save.await_args.args[0]
    component = form.components[0]
    assert component.required is True
    validator = JSONLogicValidator(DotReferenceParser())
    validator(component.jsonlogic, {"text": "a" * 1000})
    with pytest.raises(JSONLogicValidationException) as error:
        validator(component.jsonlogic, {"text": "a" * 1001})
    assert error.value.msg == "Meldingtekst moet 1000 tekens of minder zijn."


def test_create_static_forms_command() -> None:
    with patch.object(static_forms, "async_create_static_forms", new_callable=AsyncMock) as create:
        result = CliRunner().invoke(static_forms.app, [])

    assert result.exit_code == 0, result.output
    create.assert_awaited_once()
