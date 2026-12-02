import datetime as dt
import os
from collections.abc import Generator
from datetime import datetime, timedelta
from typing import Any, cast
from uuid import uuid4

import pytest
from fastapi import FastAPI
from geoalchemy2 import WKBElement
from mailpit.client.api import API
from meldingen_core.statemachine import MeldingBackofficeStates, MeldingStates
from pydantic import TypeAdapter
from pytest import FixtureRequest
from sqlalchemy import select
from sqlalchemy.exc import NoResultFound
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.orderinglist import OrderingList

from meldingen.authentication import authenticate_user, is_authenticated_request
from meldingen.config import settings
from meldingen.models import (
    AnswerTypeEnum,
    Asset,
    AssetType,
    Attachment,
    Classification,
    DateAnswer,
    Form,
    FormIoCheckBoxComponent,
    FormIoComponentTypeEnum,
    FormIoComponentValue,
    FormIoDateComponent,
    FormIoFormDisplayEnum,
    FormIoPanelComponent,
    FormIoRadioComponent,
    FormIoSelectComponent,
    FormIoSelectComponentData,
    FormIoSelectComponentValue,
    FormIoTextAreaComponent,
    FormIoTextFieldComponent,
    FormIoTimeComponent,
    Label,
    Melding,
    Note,
    Question,
    Source,
    StaticForm,
    StaticFormTypeEnum,
    TextAnswer,
    TimeAnswer,
    User,
    ValueLabelAnswer,
)
from meldingen.utils import utc_now


@pytest.fixture
def melding_text(request: FixtureRequest) -> str:
    """Fixture providing a test melding text."""

    if hasattr(request, "param"):
        return str(request.param)
    else:
        return "This is a test melding."


@pytest.fixture
def melding_state(request: FixtureRequest) -> str | None:
    if hasattr(request, "param"):
        return str(request.param)
    else:
        return None


@pytest.fixture
def melding_token(request: FixtureRequest) -> str | None:
    if hasattr(request, "param"):
        return str(request.param)

    return None


@pytest.fixture
def melding_geo_location(request: FixtureRequest) -> str | None:
    if hasattr(request, "param"):
        return str(request.param)

    return None


@pytest.fixture
def melding_token_expires(request: FixtureRequest) -> dt.datetime | None:
    if hasattr(request, "param"):
        timedelta_adapter = TypeAdapter(timedelta)
        return utc_now() - timedelta_adapter.validate_python(request.param)

    return None


@pytest.fixture
def melding_email(request: FixtureRequest) -> str | None:
    if hasattr(request, "param") and request.param is not None:
        return str(request.param)
    else:
        return None


@pytest.fixture
def melding_phone(request: FixtureRequest) -> str | None:
    if hasattr(request, "param") and request.param is not None:
        return str(request.param)
    else:
        return None


@pytest.fixture
def melding_public_id(request: FixtureRequest) -> str:
    if hasattr(request, "param") and request.param is not None:
        return str(request.param)
    else:
        return "PUBMEL"


@pytest.fixture
def melding_street(request: FixtureRequest) -> str | None:
    if hasattr(request, "param") and request.param is not None:
        return str(request.param)
    else:
        return None


@pytest.fixture
def melding_house_number(request: FixtureRequest) -> int | None:
    if hasattr(request, "param") and request.param is not None:
        return int(request.param)
    else:
        return None


@pytest.fixture
def melding_house_number_addition(request: FixtureRequest) -> str | None:
    if hasattr(request, "param") and request.param is not None:
        return str(request.param)
    else:
        return None


@pytest.fixture
def melding_postal_code(request: FixtureRequest) -> str | None:
    if hasattr(request, "param") and request.param is not None:
        return str(request.param)
    else:
        return None


@pytest.fixture
def melding_city(request: FixtureRequest) -> str | None:
    if hasattr(request, "param") and request.param is not None:
        return str(request.param)
    else:
        return None


@pytest.fixture
def melding_urgency(request: FixtureRequest) -> int:
    if hasattr(request, "param") and request.param is not None:
        return int(request.param)
    else:
        return 0


@pytest.fixture
def melding_labels(request: FixtureRequest) -> list[str]:
    if hasattr(request, "param") and request.param is not None:
        return list(request.param)
    else:
        return []


@pytest.fixture
async def melding(
    db_session: AsyncSession,
    melding_text: str,
    melding_public_id: str,
    melding_state: str | None,
    melding_token: str | None,
    melding_token_expires: datetime | None,
    melding_geo_location: str | None,
    melding_street: str | None,
    melding_house_number: int | None,
    melding_house_number_addition: str | None,
    melding_postal_code: str | None,
    melding_city: str | None,
    melding_email: str | None,
    melding_phone: str | None,
    melding_labels: list[str],
    melding_urgency: int,
    classification: Classification,
) -> Melding:
    melding = Melding(text=melding_text)
    melding.public_id = melding_public_id

    if melding_state is not None:
        melding.state = melding_state

    if melding_token is not None:
        melding.token = melding_token

    if melding_token_expires is not None:
        melding.token_expires = melding_token_expires

    if melding_geo_location is not None:
        melding.geo_location = melding_geo_location

    if melding_labels and len(melding_labels) > 0:
        labels = [Label(name=label_name) for label_name in melding_labels]
        melding.labels = labels

    melding.email = melding_email
    melding.phone = melding_phone
    melding.street = melding_street
    melding.postal_code = melding_postal_code
    melding.house_number = melding_house_number
    melding.house_number_addition = melding_house_number_addition
    melding.city = melding_city

    melding.urgency = melding_urgency

    melding.classification = classification

    db_session.add(melding)
    await db_session.commit()

    return melding


@pytest.fixture
async def melding_with_classification_with_asset_type(
    db_session: AsyncSession,
    melding: Melding,
    classification_with_asset_type: Classification,
) -> Melding:
    asset_type: AssetType = await classification_with_asset_type.awaitable_attrs.asset_type
    assert asset_type is not None
    asset = Asset(external_id="test_external_id", type=asset_type, melding=melding, label="label", subtype="subtype")

    melding.assets.append(asset)
    melding.classification = classification_with_asset_type

    db_session.add(melding)
    await db_session.commit()

    return melding


@pytest.fixture
async def initial_labels(db_session: AsyncSession) -> list[Label]:
    initial_labels = [
        Label(name="Melding"),
        Label(name="Aanvraag"),
        Label(name="Vraag"),
        Label(name="Klacht"),
        Label(name="Grootonderhoud"),
        Label(name="Projectverzoek"),
    ]

    db_session.add_all(initial_labels)
    await db_session.commit()

    return initial_labels


@pytest.fixture
async def initial_sources(db_session: AsyncSession) -> list[Source]:
    initial_sources = [
        Source(name="Telefoon"),
        Source(name="E-mail"),
        Source(name="Balie"),
        Source(name="Brief"),
        Source(name="Sociale media"),
        Source(name="Website"),
    ]

    db_session.add_all(initial_sources)
    await db_session.commit()

    return initial_sources


@pytest.fixture
async def form_with_multiple_questions(
    db_session: AsyncSession, melding: Melding, classification: Classification, is_required: bool
) -> Form:
    form = Form(title="Form", classification=classification)
    questions = []
    for i in range(10):
        question = Question(text=f"Question {i}")
        questions.append(question)
        panel = FormIoPanelComponent(label=f"Panel {i}", key=f"Panel Key {i}", type="panel")
        component = FormIoTextAreaComponent(label=f"Component {i}", key=f"Key {i}")
        component.question = question
        component.parent = panel
        component.required = is_required

        form.components.append(panel)

    form.components.reorder()
    form.questions = questions
    db_session.add(form)

    await db_session.commit()

    return form


@pytest.fixture
async def melding_with_text_answers(
    db_session: AsyncSession, melding: Melding, form_with_multiple_questions: Form
) -> Melding:
    questions = await form_with_multiple_questions.awaitable_attrs.questions

    numbers = [6, 3, 2, 9, 7, 1, 8, 4, 5, 0]
    for i in numbers:
        question = questions[i]
        component = await question.awaitable_attrs.component
        panel = await component.awaitable_attrs.parent if component is not None else None
        db_session.add(
            TextAnswer(
                text=f"Answer {i}",
                melding=melding,
                question=question,
                type=AnswerTypeEnum.text,
                original_question_text=question.text,
                component_position=component.position if component is not None else None,
                panel_position=panel.position if panel is not None else None,
            )
        )

    await db_session.commit()

    return melding


@pytest.fixture
async def melding_with_time_answers(
    db_session: AsyncSession, melding: Melding, form_with_multiple_questions: Form
) -> Melding:
    questions = await form_with_multiple_questions.awaitable_attrs.questions

    for i in [1, 2, 5, 6]:
        db_session.add(
            TimeAnswer(
                time=f"10:0{i}",
                melding=melding,
                question=questions[i],
                type=AnswerTypeEnum.time,
            )
        )

    await db_session.commit()

    return melding


@pytest.fixture
async def melding_with_different_answer_types(
    db_session: AsyncSession,
    melding: Melding,
    formio_time_component: FormIoTimeComponent,
    formio_text_area_component: FormIoTextAreaComponent,
    formio_date_component: FormIoDateComponent,
    formio_select_component: FormIoSelectComponent,
    formio_checkbox_component: FormIoCheckBoxComponent,
    formio_radio_component: FormIoRadioComponent,
    formio_text_field_component: FormIoTextFieldComponent,
) -> Melding:
    classification = melding.classification
    form = Form(title="test_form", display=FormIoFormDisplayEnum.form, classification=classification)

    question_components = [
        formio_text_area_component,
        formio_time_component,
        formio_date_component,
        formio_select_component,
        formio_checkbox_component,
        formio_radio_component,
        formio_text_field_component,
    ]

    # Generate panels for each question
    for i in range(1, len(question_components) + 1):
        panel = FormIoPanelComponent(
            title=f"Panel {i}",
            label=f"Page {i}",
            key=f"page{i}",
            input=False,
            type=FormIoComponentTypeEnum.panel,
            position=i,
        )
        form.components.append(panel)

    db_session.add(form)
    await db_session.commit()

    panels = await form.awaitable_attrs.components

    # Add question components to panels
    for i in range(len(question_components)):
        component = question_components[i]

        component.parent = panels[i]
        component.position = i + 1

    db_session.add(form)
    await db_session.commit()

    text_answer = TextAnswer(
        text="John Doe",
        melding=melding,
        question=Question(text="What is your name?", form=form, component=formio_text_area_component),
        type=AnswerTypeEnum.text,
        original_question_text="What is your name?",
    )

    time_answer = TimeAnswer(
        time="14:30",
        melding=melding,
        question=Question(text="What time is it?", form=form, component=formio_time_component),
        type=AnswerTypeEnum.time,
        original_question_text="What time is it?",
    )

    date_answer = DateAnswer(
        melding=melding,
        date={"value": "-1", "label": "Gisteren 31 december", "converted_date": "2025-12-31"},
        question=Question(text="When did this happen?", form=form, component=formio_date_component),
        type=AnswerTypeEnum.date,
        original_question_text="When did this happen?",
    )

    radio_answer = ValueLabelAnswer(
        melding=melding,
        values_and_labels=[{"value": "option-2", "label": "Optie #2"}],
        question=Question(text="Kies een optie", form=form, component=formio_radio_component),
        type=AnswerTypeEnum.value_label,
        original_question_text="Kies een optie",
    )

    select_answer = ValueLabelAnswer(
        melding=melding,
        values_and_labels=[{"value": "option-1", "label": "Optie #1"}, {"value": "option-2", "label": "Optie #2"}],
        question=Question(text="Kies een optie", form=form, component=formio_select_component),
        type=AnswerTypeEnum.value_label,
        original_question_text="Kies een optie",
    )

    checkbox_answer = ValueLabelAnswer(
        melding=melding,
        values_and_labels=[{"value": "option-3", "label": "Optie #3"}],
        question=Question(text="Vink aan wat voor jou geldt", form=form, component=formio_checkbox_component),
        type=AnswerTypeEnum.value_label,
        original_question_text="Vink aan wat voor jou geldt",
    )

    text_field_answer = TextAnswer(
        text="Jane Doe",
        melding=melding,
        question=Question(text="Vul uw naam in", form=form, component=formio_text_field_component),
        type=AnswerTypeEnum.text,
        original_question_text="Vul uw naam in",
    )

    db_session.add_all(
        [text_answer, time_answer, date_answer, radio_answer, select_answer, checkbox_answer, text_field_answer]
    )
    await db_session.commit()

    return melding


@pytest.fixture
async def melding_with_asset(
    db_session: AsyncSession, melding_with_classification_with_asset_type: Melding, asset: Asset
) -> Melding:
    melding_with_classification_with_asset_type.assets.append(asset)

    await db_session.commit()

    return melding_with_classification_with_asset_type


@pytest.fixture
async def melding_with_assets(
    db_session: AsyncSession,
    melding_with_classification_with_asset_type: Melding,
    asset_type: AssetType,
) -> Melding:
    for i in range(5):
        asset = Asset(
            external_id=f"external_id_{i}",
            type=asset_type,
            melding=melding_with_classification_with_asset_type,
            label="label",
            subtype="subtype",
        )
        db_session.add(asset)
        melding_with_classification_with_asset_type.assets.append(asset)
        db_session.add(melding_with_classification_with_asset_type)

    await db_session.commit()

    return melding_with_classification_with_asset_type


@pytest.fixture
async def melding_with_assets_with_classification_and_asset_type(
    db_session: AsyncSession,
    melding: Melding,
    classification_with_asset_type: Classification,
) -> Melding:
    asset_type: AssetType = await classification_with_asset_type.awaitable_attrs.asset_type
    assert asset_type is not None

    melding.classification = classification_with_asset_type

    for i in range(5):
        asset = Asset(
            external_id=f"external_id_{i}", type=asset_type, melding=melding, label="label", subtype="subtype"
        )
        db_session.add(asset)
        melding.assets.append(asset)
        db_session.add(melding)

    await db_session.commit()

    return melding


@pytest.fixture
async def melding_with_some_answers(
    db_session: AsyncSession, melding: Melding, form_with_multiple_questions: Form
) -> Melding:
    questions = await form_with_multiple_questions.awaitable_attrs.questions

    numbers = [6, 3, 2, 9, 7]
    for i in numbers:
        question = questions[i]
        component = await question.awaitable_attrs.component
        panel = await component.awaitable_attrs.parent if component is not None else None
        db_session.add(
            TextAnswer(
                text=f"Answer {i}",
                melding=melding,
                question=question,
                type=AnswerTypeEnum.text,
                original_question_text=question.text,
                component_position=component.position if component is not None else None,
                panel_position=panel.position if panel is not None else None,
            )
        )

    await db_session.commit()

    return melding


@pytest.fixture
async def meldingen(
    db_session: AsyncSession, melding_text: str, default_classification: Classification
) -> list[Melding]:
    meldingen = []
    for i in range(10):
        melding = Melding(text=f"{melding_text} {i}")
        melding.public_id = f"MELDI{i}"
        melding.state = MeldingBackofficeStates.PROCESSING
        melding.classification = default_classification

        db_session.add(melding)
        meldingen.append(melding)

    await db_session.commit()

    return meldingen


@pytest.fixture
def melding_locations(request: FixtureRequest) -> list[str]:
    if hasattr(request, "param"):
        return request.param

    return []


@pytest.fixture
async def meldingen_with_location(
    db_session: AsyncSession, melding_locations: list[str], default_classification: Classification
) -> list[Melding]:
    meldingen = []
    for i, location in enumerate(melding_locations):
        melding = Melding(text=f"Melding {i + 1}")
        melding.public_id = f"MELDI{i + 1}"
        melding.geo_location = cast(WKBElement, location)
        melding.state = MeldingBackofficeStates.PROCESSING
        melding.classification = default_classification

        db_session.add(melding)
        meldingen.append(melding)

    await db_session.commit()

    for melding in meldingen:
        await db_session.refresh(melding)

    return meldingen


@pytest.fixture
def melding_states(request: FixtureRequest) -> list[MeldingStates]:
    if hasattr(request, "param"):
        param: list[MeldingStates] = request.param
        return param

    return []


@pytest.fixture
async def meldingen_with_different_states(
    db_session: AsyncSession, melding_states: list[MeldingStates], default_classification: Classification
) -> list[Melding]:
    meldingen = []
    for i, state in enumerate(melding_states):
        melding = Melding(text=f"Melding {i + 1}")
        melding.public_id = f"MELDI{i + 1}"
        melding.state = state
        melding.classification = default_classification

        db_session.add(melding)
        meldingen.append(melding)

    await db_session.commit()

    for melding in meldingen:
        await db_session.refresh(melding)

    return meldingen


@pytest.fixture
async def meldingen_with_different_states_and_locations(
    db_session: AsyncSession,
    melding_states: list[MeldingStates],
    melding_locations: list[str],
    default_classification: Classification,
) -> list[Melding]:
    meldingen = []

    for i, state in enumerate(melding_states):
        location = cast(WKBElement, melding_locations[i])
        melding = Melding(text=f"Melding {i + 1}")
        melding.public_id = f"MELDI{i + 1}"
        melding.state = state
        melding.geo_location = location
        melding.classification = default_classification

        db_session.add(melding)
        meldingen.append(melding)

    await db_session.commit()

    for melding in meldingen:
        await db_session.refresh(melding)

    return meldingen


@pytest.fixture
async def note(db_session: AsyncSession, melding: Melding, user: User) -> Note:
    note = Note(
        text="An existing note",
        melding=melding,
        user=user,
    )
    db_session.add(note)
    await db_session.commit()
    return note


@pytest.fixture
async def reply_note(db_session: AsyncSession, melding: Melding, user: User, note: Note) -> Note:
    new_note = Note(
        text="A reply note",
        melding=melding,
        user=user,
        parent_note=note,
        parent_note_text_snapshot=note.text,
        parent_updated_at_snapshot=note.updated_at,
    )
    new_note.created_at = utc_now() + timedelta(hours=1)
    new_note.updated_at = new_note.created_at

    db_session.add(new_note)
    await db_session.commit()
    return new_note


@pytest.fixture
def user_username(request: FixtureRequest) -> str:
    if hasattr(request, "param") and request.param is not None:
        return str(request.param)
    else:
        return "user"


@pytest.fixture
def user_email(request: FixtureRequest) -> str:
    if hasattr(request, "param") and request.param is not None:
        return str(request.param)
    else:
        return "user@example.com"


@pytest.fixture
def auth_user(app: FastAPI, user_username: str, user_email: str) -> None:
    async def authenticate_user_override() -> User:
        now = utc_now()
        user = User(username=user_username, email=user_email)
        user.id = 400
        user.created_at = now
        user.updated_at = now
        return user

    app.dependency_overrides[authenticate_user] = authenticate_user_override


@pytest.fixture
def is_authenticated_request_true(app: FastAPI) -> None:
    async def is_authenticated_request_override() -> bool:
        return True

    app.dependency_overrides[is_authenticated_request] = is_authenticated_request_override


@pytest.fixture
def is_authenticated_request_false(app: FastAPI) -> None:
    async def is_authenticated_request_override() -> bool:
        return False

    app.dependency_overrides[is_authenticated_request] = is_authenticated_request_override


@pytest.fixture
def auth_behandelaar(app: FastAPI, user: User) -> User:
    """Authenticate every request as the given (persisted) Behandelaar user."""

    async def authenticate_user_override() -> User:
        return user

    app.dependency_overrides[authenticate_user] = authenticate_user_override

    return user


# # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # #
# Classification fixture #
# # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # #
@pytest.fixture
def classification_name(request: FixtureRequest) -> str:
    if hasattr(request, "param"):
        return str(request.param)
    else:
        return "classification name"


@pytest.fixture
def new_classification_name(request: FixtureRequest) -> str:
    if hasattr(request, "param"):
        return str(request.param)
    else:
        return "new classification name"


@pytest.fixture
async def classification(db_session: AsyncSession, classification_name: str) -> Classification:

    classification = Classification(
        name=classification_name,
        service_level_objective_text="Service level objective text",
        instructions="Instructions for the classification",
    )
    db_session.add(classification)
    await db_session.commit()

    return classification


# Standalone classification fixture. This fixture creates a new classification that is not tied to any existing report.
# Use this fixture when you need a classification that is guaranteed to be different from any existing report's classification.
@pytest.fixture
async def new_classification(db_session: AsyncSession, new_classification_name: str) -> Classification:

    classification = Classification(
        name=new_classification_name,
        service_level_objective_text="Service level objective text",
        instructions="Instructions for the classification",
    )
    db_session.add(classification)
    await db_session.commit()

    return classification


# Default classification fixture. This fixture is needed to provide a fallback
# classification that can be used when no specific classification is assigned.
# Should always be loaded whenever endpoint tests are performed that involve
# classification by classifier adapter.
@pytest.fixture()
async def default_classification(db_session: AsyncSession) -> Classification:

    classification = Classification(
        name=settings.llm_fallback_classification_name,
        service_level_objective_text="Service level objective text default",
        instructions="Instructions for the classification",
    )
    db_session.add(classification)
    await db_session.commit()

    return classification


@pytest.fixture
async def classifications(db_session: AsyncSession) -> list[Classification]:
    classifications = []
    for n in range(10):
        classification = Classification(name=f"category: {n}")
        db_session.add(classification)
        classifications.append(classification)

    await db_session.commit()

    return classifications


@pytest.fixture
async def classification_with_form(db_session: AsyncSession) -> Classification:
    classification = Classification(name="test_classification")
    form = Form(title="test_form", display=FormIoFormDisplayEnum.form, classification=classification)

    db_session.add(form)
    await db_session.commit()

    return classification


@pytest.fixture
async def classification_with_asset_type(db_session: AsyncSession, asset_type: AssetType) -> Classification:
    classification = Classification(name="test_classification")
    classification.asset_type = asset_type

    db_session.add(classification)
    await db_session.commit()

    return classification


@pytest.fixture
async def classification_with_asset_type_and_form(db_session: AsyncSession) -> Classification:
    classification = Classification(name="test_classification")
    classification.asset_type = AssetType(name="test_asset_type", class_name="test_class", arguments={}, max_assets=3)
    form = Form(title="test_form", display=FormIoFormDisplayEnum.form, classification=classification)

    db_session.add(form)
    await db_session.commit()

    return classification


@pytest.fixture
def form_title(request: FixtureRequest) -> str:
    if hasattr(request, "param"):
        return str(request.param)
    else:
        return "Form"


@pytest.fixture
def is_required(request: FixtureRequest) -> bool:
    if hasattr(request, "param"):
        return bool(request.param)
    else:
        return False


@pytest.fixture
def jsonlogic(request: FixtureRequest) -> str | None:
    if hasattr(request, "param"):
        return str(request.param)
    else:
        return None


@pytest.fixture
def formio_text_area_component(
    db_session: AsyncSession,
    conditional: dict[str, Any] | None,
    is_required: bool,
    jsonlogic: str | None,
) -> FormIoTextAreaComponent:

    component = FormIoTextAreaComponent(
        label="Wat is uw klacht?",
        description="",
        key="wat-is-uw_klacht",
        type=FormIoComponentTypeEnum.text_area,
        input=True,
        auto_expand=True,
        max_char_count=255,
        conditional=conditional,
        required=is_required,
        jsonlogic=jsonlogic,
    )
    db_session.add(component)

    return component


@pytest.fixture
async def formio_select_component(
    db_session: AsyncSession, conditional: dict[str, Any] | None, is_required: bool
) -> FormIoSelectComponent:
    component = FormIoSelectComponent(
        label="Kies een optie",
        description="",
        key="kies-een-optie",
        type=FormIoComponentTypeEnum.select,
        input=True,
        conditional=conditional,
        required=is_required,
        data=FormIoSelectComponentData(
            # cast to OrderingList to prevent mypy issue
            values=cast(
                OrderingList[FormIoSelectComponentValue],
                [
                    FormIoSelectComponentValue(
                        label="Optie #1",
                        value="option-1",
                        position=1,
                    ),
                    FormIoSelectComponentValue(
                        label="Optie #2",
                        value="option-2",
                        position=2,
                    ),
                    FormIoSelectComponentValue(
                        label="Optie #3",
                        value="option-3",
                        position=3,
                    ),
                ],
            )
        ),
    )
    db_session.add(component)
    await db_session.commit()
    return component


@pytest.fixture
async def formio_radio_component(
    db_session: AsyncSession, conditional: dict[str, Any] | None, is_required: bool
) -> FormIoRadioComponent:
    component = FormIoRadioComponent(
        label="Kies een optie",
        description="",
        key="radio-kies-een-optie",
        type=FormIoComponentTypeEnum.radio,
        input=True,
        conditional=conditional,
        required=is_required,
        values=cast(
            OrderingList[FormIoComponentValue],
            [
                FormIoComponentValue(
                    label="Optie #1",
                    value="option-1",
                    position=1,
                ),
                FormIoComponentValue(
                    label="Optie #2",
                    value="option-2",
                    position=2,
                ),
                FormIoComponentValue(
                    label="Optie #3",
                    value="option-3",
                    position=3,
                ),
            ],
        ),
    )

    db_session.add(component)
    await db_session.commit()
    return component


@pytest.fixture
async def formio_text_field_component(
    db_session: AsyncSession, conditional: dict[str, Any] | None, is_required: bool, jsonlogic: str | None
) -> FormIoTextFieldComponent:
    component = FormIoTextFieldComponent(
        label="Vul uw naam in",
        description="",
        key="vul-uw-naam-in",
        type=FormIoComponentTypeEnum.text_field,
        input=True,
        required=is_required,
        conditional=conditional,
        jsonlogic=jsonlogic,
    )

    db_session.add(component)
    await db_session.commit()

    return component


@pytest.fixture
async def formio_checkbox_component(
    db_session: AsyncSession, conditional: dict[str, Any] | None, is_required: bool
) -> FormIoCheckBoxComponent:
    component = FormIoCheckBoxComponent(
        label="Vink aan wat voor jou geldt",
        description="",
        key="vink-aan",
        type=FormIoComponentTypeEnum.checkbox,
        input=True,
        conditional=conditional,
        required=is_required,
        values=cast(
            OrderingList[FormIoComponentValue],
            [
                FormIoComponentValue(
                    label="Optie #1",
                    value="option-1",
                    position=1,
                ),
                FormIoComponentValue(
                    label="Optie #2",
                    value="option-2",
                    position=2,
                ),
                FormIoComponentValue(
                    label="Optie #3",
                    value="option-3",
                    position=3,
                ),
            ],
        ),
    )

    db_session.add(component)
    await db_session.commit()

    return component


@pytest.fixture
def conditional(request: FixtureRequest) -> dict[str, Any] | None:
    if hasattr(request, "param"):
        return dict(request.param)
    else:
        return None


@pytest.fixture
async def form(
    db_session: AsyncSession,
    form_title: str,
    formio_text_area_component: FormIoTextAreaComponent,
) -> Form:
    form = Form(title=form_title, display=FormIoFormDisplayEnum.form)

    components = await form.awaitable_attrs.components
    components.append(formio_text_area_component)

    question = Question(text=formio_text_area_component.description, form=form)

    formio_text_area_component.question = question

    db_session.add(form)
    await db_session.commit()

    return form


@pytest.fixture
def form_panel(db_session: AsyncSession) -> FormIoPanelComponent:
    panel = FormIoPanelComponent(
        title="Panel 1",
        label="Page 1",
        key="page1",
        input=False,
        type=FormIoComponentTypeEnum.panel,
    )
    db_session.add(panel)
    return panel


@pytest.fixture
def formio_date_component_day_range(request: FixtureRequest) -> int:
    if hasattr(request, "param"):
        return int(request.param)
    else:
        return 7


@pytest.fixture
def formio_date_component(db_session: AsyncSession, formio_date_component_day_range: int) -> FormIoDateComponent:
    component = FormIoDateComponent(
        label="Datum",
        description="",
        key="datum",
        type=FormIoComponentTypeEnum.date,
        input=True,
        day_range=formio_date_component_day_range,
    )
    db_session.add(component)
    return component


@pytest.fixture
async def form_with_date_component(
    db_session: AsyncSession,
    form_title: str,
    form_panel: FormIoPanelComponent,
    formio_date_component: FormIoDateComponent,
    melding: Melding,
    conditional: dict[str, Any] | None,
) -> Form:
    form = Form(title=form_title, display=FormIoFormDisplayEnum.form, classification=melding.classification)

    formio_date_component.conditional = conditional

    form_components = await form.awaitable_attrs.components
    form_components.append(form_panel)

    panel_components = await form_panel.awaitable_attrs.components
    panel_components.append(formio_date_component)

    question = Question(text="Vanaf welke dag speelt dit?", form=form)

    formio_date_component.question = question

    db_session.add(form)
    await db_session.commit()

    return form


@pytest.fixture
async def form_with_select_component(
    db_session: AsyncSession,
    form_title: str,
    form_panel: FormIoPanelComponent,
    formio_select_component: FormIoSelectComponent,
    melding: Melding,
    conditional: dict[str, Any] | None,
) -> Form:
    form = Form(title=form_title, display=FormIoFormDisplayEnum.form, classification=melding.classification)

    formio_select_component.conditional = conditional

    form_components = await form.awaitable_attrs.components
    form_components.append(form_panel)

    panel_components = await form_panel.awaitable_attrs.components
    panel_components.append(formio_select_component)

    question = Question(text="Kies een optie", form=form)

    formio_select_component.question = question

    db_session.add(form)
    await db_session.commit()

    return form


@pytest.fixture
async def form_with_checkbox_component(
    db_session: AsyncSession,
    form_title: str,
    form_panel: FormIoPanelComponent,
    formio_checkbox_component: FormIoCheckBoxComponent,
    melding: Melding,
    conditional: dict[str, Any] | None,
) -> Form:
    form = Form(title=form_title, display=FormIoFormDisplayEnum.form, classification=melding.classification)

    formio_checkbox_component.conditional = conditional

    form_components = await form.awaitable_attrs.components
    form_components.append(form_panel)

    panel_components = await form_panel.awaitable_attrs.components
    panel_components.append(formio_checkbox_component)

    question = Question(text="Vink aan wat voor jou geldt", form=form)

    formio_checkbox_component.question = question

    db_session.add(form)
    await db_session.commit()

    return form


@pytest.fixture
async def form_with_radio_component(
    db_session: AsyncSession,
    form_title: str,
    form_panel: FormIoPanelComponent,
    formio_radio_component: FormIoRadioComponent,
    melding: Melding,
    conditional: dict[str, Any] | None,
) -> Form:
    form = Form(title=form_title, display=FormIoFormDisplayEnum.form, classification=melding.classification)

    formio_radio_component.conditional = conditional

    form_components = await form.awaitable_attrs.components
    form_components.append(form_panel)

    panel_components = await form_panel.awaitable_attrs.components
    panel_components.append(formio_radio_component)

    question = Question(text="Kies een optie", form=form)

    formio_radio_component.question = question

    db_session.add(form)
    await db_session.commit()

    return form


@pytest.fixture
def formio_time_component(db_session: AsyncSession, is_required: bool) -> FormIoTimeComponent:
    component = FormIoTimeComponent(
        label="Tijd",
        description="",
        key="tijd",
        type=FormIoComponentTypeEnum.time,
        input=True,
        required=is_required,
    )
    db_session.add(component)
    return component


@pytest.fixture
async def form_with_time_component(
    db_session: AsyncSession,
    form_title: str,
    form_panel: FormIoPanelComponent,
    formio_time_component: FormIoTimeComponent,
    melding: Melding,
    conditional: dict[str, Any] | None,
) -> Form:
    form = Form(title=form_title, display=FormIoFormDisplayEnum.form, classification=melding.classification)

    formio_time_component.conditional = conditional

    form_components = await form.awaitable_attrs.components
    form_components.append(form_panel)

    panel_components = await form_panel.awaitable_attrs.components
    panel_components.append(formio_time_component)

    question = Question(text="Hoe laat was dit?", form=form)

    formio_time_component.question = question

    db_session.add(form)
    await db_session.commit()

    return form


@pytest.fixture
async def form_with_mixed_required_components(db_session: AsyncSession, classification: Classification) -> Form:
    form = Form(title="mixed_required_form", display=FormIoFormDisplayEnum.form, classification=classification)

    panel = FormIoPanelComponent(
        title="Panel 1",
        label="Page 1",
        key="page1-mixed",
        input=False,
        type=FormIoComponentTypeEnum.panel,
    )

    conditional_component = FormIoTextAreaComponent(
        label="Conditional required",
        description="",
        key="conditional-required",
        type=FormIoComponentTypeEnum.text_area,
        input=True,
        required=True,
        conditional={"when": "show_conditional", "eq": True},
    )

    required_component = FormIoTextFieldComponent(
        label="Required no conditional",
        description="",
        key="required-no-conditional",
        type=FormIoComponentTypeEnum.text_field,
        input=True,
        required=True,
        conditional=None,
    )

    form_components = await form.awaitable_attrs.components
    form_components.append(panel)

    panel_components = await panel.awaitable_attrs.components
    panel_components.extend([conditional_component, required_component])

    conditional_question = Question(text="Conditional question", form=form, component=conditional_component)
    required_question = Question(text="Required question", form=form, component=required_component)

    form.questions = [conditional_question, required_question]

    db_session.add_all(
        [
            form,
            panel,
            conditional_component,
            required_component,
            conditional_question,
            required_question,
        ]
    )
    await db_session.commit()

    return form


@pytest.fixture
async def melding_with_mixed_required_components(
    db_session: AsyncSession, form_with_mixed_required_components: Form, melding: Melding
) -> Melding:

    # Only answer the conditional required question; leave the non-conditional required question unanswered.
    questions = await form_with_mixed_required_components.awaitable_attrs.questions
    conditional_question = None
    for q in questions:
        component = await q.awaitable_attrs.component
        if component.conditional is not None:
            conditional_question = q
            break

    assert conditional_question is not None

    db_session.add(
        TextAnswer(
            text="Answered conditional question",
            melding=melding,
            question=conditional_question,
            type=AnswerTypeEnum.text,
        )
    )

    db_session.add(melding)
    await db_session.commit()
    await db_session.refresh(melding)

    return melding


@pytest.fixture
async def melding_with_mixed_required_components_all_answered(
    db_session: AsyncSession, form_with_mixed_required_components: Form, melding: Melding
) -> Melding:
    questions = await form_with_mixed_required_components.awaitable_attrs.questions

    conditional_question = None
    required_question = None
    for q in questions:
        component = await q.awaitable_attrs.component
        if component.conditional is not None:
            conditional_question = q
        else:
            required_question = q

    assert conditional_question is not None
    assert required_question is not None

    db_session.add_all(
        [
            TextAnswer(
                text="Answered conditional question",
                melding=melding,
                question=conditional_question,
                type=AnswerTypeEnum.text,
            ),
            TextAnswer(
                text="Answered required question",
                melding=melding,
                question=required_question,
                type=AnswerTypeEnum.text,
            ),
            melding,
        ]
    )

    await db_session.commit()
    await db_session.refresh(melding)

    return melding


@pytest.fixture
async def form_with_classification(
    db_session: AsyncSession,
    form_title: str,
    formio_text_area_component: FormIoTextAreaComponent,
    conditional: dict[str, Any] | None,
) -> Form:
    form = Form(title=form_title, display=FormIoFormDisplayEnum.form)

    panel = FormIoPanelComponent(
        title="Panel 1",
        label="Page 1",
        key="page1",
        input=False,
        type=FormIoComponentTypeEnum.panel,
    )

    panel_components = await panel.awaitable_attrs.components
    panel_components.append(formio_text_area_component)

    components = await form.awaitable_attrs.components
    components.append(panel)

    question = Question(text=formio_text_area_component.description, form=form)

    db_session.add(question)

    formio_text_area_component.question = question

    classification_name = "test_classification"

    result = await db_session.execute(select(Classification).where(Classification.name == classification_name))
    classification = result.scalars().one_or_none()
    if classification is None:
        classification = Classification(classification_name)
        db_session.add(classification)

    form.classification = classification
    form.questions.append(question)
    db_session.add(form)

    await db_session.commit()

    return form


@pytest.fixture
async def forms(db_session: AsyncSession) -> list[Form]:
    forms = []
    for n in range(1, 11):
        form = Form(title=f"Form #{n}", display=FormIoFormDisplayEnum.form)

        db_session.add(form)

        forms.append(form)

    await db_session.commit()

    return forms


@pytest.fixture
async def primary_form(db_session: AsyncSession) -> StaticForm:
    try:
        statement = select(StaticForm).where(StaticForm.type == StaticFormTypeEnum.primary)

        result = await db_session.execute(statement)
        primary_form = result.scalars().one()
    except NoResultFound:
        primary_form = StaticForm(
            type=StaticFormTypeEnum.primary, title="Primary form", display=FormIoFormDisplayEnum.form
        )

        component = FormIoTextAreaComponent(
            label="Waar gaat het om?",
            description="",
            key="waar-gaat-het-om",
            type=FormIoComponentTypeEnum.text_area,
            input=True,
            auto_expand=True,
            max_char_count=255,
            jsonlogic='{"if": [{"<=": [{"length": [{"var": "text"}]},1000]},true,"Meldingtekst moet 1000 tekens of minder zijn."]}',
        )

        components = await primary_form.awaitable_attrs.components
        components.append(component)

        db_session.add(primary_form)
        await db_session.commit()

    return primary_form


@pytest.fixture
async def static_forms(db_session: AsyncSession) -> list[StaticForm]:
    static_forms = []
    for form_type in StaticFormTypeEnum:
        title = form_type.capitalize()
        form = StaticForm(
            type=StaticFormTypeEnum[form_type],
            title=f"{title}",
            display=FormIoFormDisplayEnum.form,
        )

        component = FormIoTextAreaComponent(
            label=f"{form_type}",
            description="",
            key=f"{form_type}",
            type=FormIoComponentTypeEnum.text_area,
            input=True,
            auto_expand=True,
            max_char_count=255,
        )

        components = await form.awaitable_attrs.components
        components.append(component)

        db_session.add(form)
        static_forms.append(form)

    await db_session.commit()

    return static_forms


@pytest.fixture
def attachment_filename(request: FixtureRequest) -> str:
    if hasattr(request, "param"):
        return str(request.param)

    return "test.jpg"


@pytest.fixture
async def attachment(db_session: AsyncSession, melding: Melding, attachment_filename: str) -> Attachment:
    attachment = Attachment(original_filename=attachment_filename, original_media_type="image/jpeg", melding=melding)
    attachment.file_path = f"/tmp/{uuid4()}/{attachment_filename}"

    db_session.add(attachment)
    await db_session.commit()

    return attachment


@pytest.fixture
async def melding_without_optimized_attachments_and_thumbnails(db_session: AsyncSession, melding: Melding) -> Melding:
    for i in range(9):
        filename = f"test{i}.jpg"
        attachment = Attachment(original_filename=filename, original_media_type="image/jpeg", melding=melding)
        attachment.file_path = f"/tmp/{uuid4()}/{filename}"

        db_session.add(attachment)

    await db_session.commit()
    await db_session.refresh(melding)

    return melding


@pytest.fixture
async def melding_with_attachments(db_session: AsyncSession, melding: Melding) -> Melding:
    for i in range(9):
        path_uuid = uuid4()
        filename = f"test{i}.jpg"
        attachment = Attachment(
            original_filename=filename,
            original_media_type="image/jpeg",
            melding=melding,
            thumbnail_media_type="image/webp",
            optimized_media_type="image/webp",
        )
        attachment.file_path = f"/tmp/{path_uuid}/{filename}"
        attachment.thumbnail_path = f"/tmp/{path_uuid}/{filename}"
        attachment.optimized_path = f"/tmp/{path_uuid}/{filename}"

        db_session.add(attachment)

    await db_session.commit()
    await db_session.refresh(melding)

    return melding


@pytest.fixture
async def melding_with_attachments_and_users(
    db_session: AsyncSession, melding_with_attachments: Melding, user: User
) -> Melding:
    for attachment in await melding_with_attachments.awaitable_attrs.attachments:
        attachment.user = user
        db_session.add(attachment)

    await db_session.commit()
    await db_session.refresh(melding_with_attachments)

    return melding_with_attachments


@pytest.fixture
async def geojson_geometry(request: FixtureRequest) -> dict[str, Any] | None:
    if hasattr(request, "param"):
        return dict(request.param)

    return None


@pytest.fixture
async def geojson(geojson_geometry: dict[str, Any]) -> dict[str, Any]:
    if geojson_geometry is not None:
        geometry = geojson_geometry
    else:
        geometry = {"type": "Point", "coordinates": [52.3680605, 4.897092]}

    return {
        "type": "Feature",
        "geometry": geometry,
        "properties": {},
    }


@pytest.fixture
def asset_type_name(request: FixtureRequest) -> str:
    if hasattr(request, "param"):
        return str(request.param)

    return "test_asset_type"


@pytest.fixture
def asset_type_class_name(request: FixtureRequest) -> str:
    if hasattr(request, "param"):
        return str(request.param)

    return "test.AssetTypeClassName"


@pytest.fixture
def asset_type_arguments(request: FixtureRequest) -> dict[str, Any]:
    return {}


@pytest.fixture
def asset_type_max_assets(request: FixtureRequest) -> int:
    return 10


@pytest.fixture
async def asset_type(
    db_session: AsyncSession,
    asset_type_name: str,
    asset_type_class_name: str,
    asset_type_arguments: dict[str, Any],
    asset_type_max_assets: int,
) -> AssetType:
    asset_type = AssetType(
        name=asset_type_name,
        class_name=asset_type_class_name,
        arguments=asset_type_arguments,
        max_assets=asset_type_max_assets,
    )

    db_session.add(asset_type)
    await db_session.commit()

    return asset_type


@pytest.fixture
async def asset_types(db_session: AsyncSession) -> list[AssetType]:
    asset_types = []
    for i in range(10):
        asset_type = AssetType(f"asset type: {i}", f"package.module.ClassName{i}", {}, 3)
        db_session.add(asset_type)
        asset_types.append(asset_type)

    await db_session.commit()

    return asset_types


@pytest.fixture
async def asset(db_session: AsyncSession, asset_type: AssetType, melding: Melding) -> Asset:
    asset = Asset("some_external_id", asset_type, melding=melding, label="label", subtype="subtype")

    db_session.add(asset)
    await db_session.commit()

    return asset


@pytest.fixture
def meldingen_mailpit_api(mailpit_api: API) -> Generator[API, Any, Any]:
    mailpit_api.mailpit_url = os.environ.get("TEST_MAILPIT_URL", "http://mailpit:8025")
    yield mailpit_api
