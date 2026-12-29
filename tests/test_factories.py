from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Literal
from unittest.mock import Mock, patch

import pytest
from azure.storage.blob.aio import ContainerClient
from meldingen_core.statemachine import MeldingStates
from sqlalchemy import cast

from meldingen.factories import (
    AnswerFactory,
    AssetFactory,
    AttachmentFactory,
    AzureFilesystemFactory,
    FormIoQuestionComponentFactory,
    NoteFactory,
    UnsupportedAnswerTypeException,
    UnsupportedFormComponentTypeException,
)
from meldingen.models import (
    Answer,
    AnswerTypeEnum,
    AssetType,
    Attachment,
    DateAnswer,
    FormIoCheckBoxComponent,
    FormIoComponentTypeEnum,
    FormIoDateComponent,
    FormIoQuestionComponent,
    FormIoRadioComponent,
    FormIoSelectComponent,
    FormIoTextAreaComponent,
    FormIoTextFieldComponent,
    FormIoTimeComponent,
    Melding,
    Note,
    Question,
    TextAnswer,
    TimeAnswer,
    User,
    ValueLabelAnswer,
)
from meldingen.schemas.input import (
    AnswerInputUnion,
    DateAnswerInput,
    TextAnswerInput,
    TimeAnswerInput,
    ValueLabelAnswerInput,
)
from meldingen.schemas.types import DateAnswerObject, ValueLabelObject


def test_attachment_factory() -> None:
    factory = AttachmentFactory()
    user = User(username="behandelaar", email="user@example.com")
    attachment = factory("original_filename.txt", Melding("melding text"), "image/png", user)

    assert isinstance(attachment, Attachment)


def test_note_factory() -> None:
    factory = NoteFactory()
    melding = Melding("melding text")
    user = User(username="behandelaar", email="behandelaar@example.com")

    note = factory("a note", melding, user)

    assert isinstance(note, Note)
    assert note.text == "a note"
    assert note.melding is melding
    assert note.user is user


def test_note_factory_snapshots_parent_note() -> None:
    melding = Melding("melding text")
    user = User(username="behandelaar", email="behandelaar@example.com")
    parent = Note("original text", melding, user)
    updated_at = datetime(2026, 1, 1, tzinfo=UTC)
    parent.updated_at = updated_at

    reply = NoteFactory()("reply", melding, user, parent)
    parent.text = "edited text"
    parent.updated_at = datetime(2026, 1, 2, tzinfo=UTC)

    assert reply.parent_note is parent
    assert reply.parent_note_text_snapshot == "original text"
    assert reply.parent_updated_at_snapshot == updated_at


def test_asset_factory() -> None:
    asset_type = AssetType("Trees", "Tree", {}, 3)
    melding = Melding("melding text")

    asset = AssetFactory()("tree-123", asset_type, melding, "Oak", "tree")

    assert asset.external_id == "tree-123"
    assert asset.type is asset_type
    assert asset.melding is melding
    assert asset.label == "Oak"
    assert asset.subtype == "tree"


@pytest.mark.anyio
async def test_azure_filesystem_factory() -> None:
    client = Mock(spec=ContainerClient)
    finalized = []

    async def clients() -> AsyncIterator[ContainerClient]:
        try:
            yield client
        finally:
            finalized.append(True)

    with (
        patch("meldingen.dependencies.azure_container_client", clients),
        patch("meldingen.dependencies.filesystem_adapter") as adapter,
        patch("meldingen.dependencies.filesystem") as filesystem,
    ):
        filesystems = [item async for item in AzureFilesystemFactory()()]

    adapter.assert_called_once_with(client)
    filesystem.assert_called_once_with(adapter.return_value)
    assert filesystems == [filesystem.return_value]
    assert finalized == [True]


def test_answer_factory_populates_snapshot_fields() -> None:
    factory = AnswerFactory()
    melding = Melding(text="t", state=MeldingStates.CLASSIFIED)
    question = Question(text="What is your name?")
    answer_input = TextAnswerInput(type="text", text="Alice")

    answer = factory(
        answer_input=answer_input,
        melding=melding,
        question=question,
        component_position=2,
        panel_position=1,
    )

    assert isinstance(answer, TextAnswer)
    assert answer.original_question_text == "What is your name?"
    assert answer.component_position == 2
    assert answer.panel_position == 1


def test_answer_factory_accepts_null_panel() -> None:
    factory = AnswerFactory()
    melding = Melding(text="t", state=MeldingStates.CLASSIFIED)
    question = Question(text="Q")
    answer_input = TextAnswerInput(type="text", text="x")

    answer = factory(
        answer_input=answer_input,
        melding=melding,
        question=question,
        component_position=1,
        panel_position=None,
    )

    assert answer.panel_position is None


@pytest.mark.parametrize(
    "answer_input,answer_class,field,expected",
    [
        (TimeAnswerInput(type="time", time="12:34"), TimeAnswer, "time", "12:34"),
        (TimeAnswerInput(type="time", time=None), TimeAnswer, "time", None),
        (
            DateAnswerInput(
                type="date",
                date=DateAnswerObject(value="today", label="Today", converted_date="2026-01-01"),
            ),
            DateAnswer,
            "date",
            {"value": "today", "label": "Today", "converted_date": "2026-01-01"},
        ),
        (
            ValueLabelAnswerInput(
                type="value_label",
                values_and_labels=[
                    ValueLabelObject(value="oak", label="Oak"),
                    ValueLabelObject(value="elm", label="Elm"),
                ],
            ),
            ValueLabelAnswer,
            "values_and_labels",
            [{"value": "oak", "label": "Oak"}, {"value": "elm", "label": "Elm"}],
        ),
    ],
)
def test_answer_factory_non_text_answers(
    answer_input: AnswerInputUnion, answer_class: type[Answer], field: str, expected: object
) -> None:
    melding = Melding("melding text")
    question = Question(text="Question text")

    answer = AnswerFactory()(answer_input, melding, question, component_position=2, panel_position=1)

    assert isinstance(answer, answer_class)
    assert getattr(answer, field) == expected
    assert answer.type == answer_input.type
    assert answer.melding is melding
    assert answer.question is question
    assert answer.original_question_text == "Question text"
    assert answer.component_position == 2
    assert answer.panel_position == 1


def test_answer_factory_rejects_unsupported_type() -> None:
    # Satisfy the type checker, impose as a valid AnswerTypeEnum literal
    type = cast(Literal[AnswerTypeEnum.text], "unsupported")
    answer_input = TextAnswerInput.model_construct(type=type, text="text")

    with pytest.raises(UnsupportedAnswerTypeException, match="Unsupported answer type: unsupported"):
        AnswerFactory()(answer_input, Melding("melding text"), Question(text="Question"))


@pytest.mark.parametrize(
    "component_type,component_class",
    [
        (FormIoComponentTypeEnum.text_area, FormIoTextAreaComponent),
        (FormIoComponentTypeEnum.text_field, FormIoTextFieldComponent),
        (FormIoComponentTypeEnum.time, FormIoTimeComponent),
        (FormIoComponentTypeEnum.date, FormIoDateComponent),
        (FormIoComponentTypeEnum.select, FormIoSelectComponent),
        (FormIoComponentTypeEnum.radio, FormIoRadioComponent),
        (FormIoComponentTypeEnum.checkbox, FormIoCheckBoxComponent),
    ],
)
def test_form_component_factory(
    component_type: FormIoComponentTypeEnum, component_class: type[FormIoQuestionComponent]
) -> None:
    component = FormIoQuestionComponentFactory()(
        {"type": component_type, "label": "Question", "key": "question", "required": True, "position": 2}
    )

    assert isinstance(component, component_class)
    assert component.type == component_type
    assert component.label == "Question"
    assert component.key == "question"
    assert component.required is True
    assert component.position == 2


@pytest.mark.parametrize(
    "component_type,message",
    [
        ("panel", "Panel components are not supported in this context."),
        ("unsupported", "Unsupported form component type: unsupported"),
        (None, "Unsupported form component type: None"),
    ],
)
def test_form_component_factory_rejects_unsupported_type(component_type: str | None, message: str) -> None:
    with pytest.raises(UnsupportedFormComponentTypeException, match=message):
        FormIoQuestionComponentFactory()({"type": component_type})
