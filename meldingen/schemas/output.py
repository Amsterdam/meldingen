from datetime import datetime
from typing import Annotated, Any, Literal, Union

from pydantic import AliasGenerator, BaseModel, ConfigDict, EmailStr, Field, field_serializer
from pydantic.alias_generators import to_camel
from pydantic_jsonlogic import JSONLogic

from meldingen.models import AnswerTypeEnum
from meldingen.schemas.types import (
    DateAnswerObject,
    DaysType,
    FormIOConditional,
    GeoJson,
    OptimizedMediaObject,
    PhoneNumber,
    ThumbnailObject,
    ValueLabelObject,
)

### Form.io ###


class BaseOutputModel(BaseModel):
    id: int
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, created_at: datetime) -> str:
        return created_at.strftime("%Y-%m-%dT%H:%M:%SZ")

    @field_serializer("updated_at")
    def serialize_updated_at(self, updated_at: datetime) -> str:
        return updated_at.strftime("%Y-%m-%dT%H:%M:%SZ")


class UserOutput(BaseOutputModel):
    email: str
    username: str


class BaseFormOutput(BaseOutputModel):
    title: str
    display: str


class AssetTypeOutput(BaseOutputModel):
    name: str
    class_name: str
    arguments: dict[str, Any]
    max_assets: int


class SimpleClassificationOutput(BaseOutputModel):
    name: str
    instructions: str | None = Field(default=None)
    asset_type: AssetTypeOutput | None = Field(default=None)


class ClassificationOutputPublic(BaseOutputModel):
    name: str
    service_level_objective_text: str
    service_level_objective_days: int
    service_level_objective_day_type: DaysType


class ClassificationOutput(ClassificationOutputPublic):
    instructions: str | None = Field(default=None)
    form: int | None = None
    asset_type: int | None = None


class LabelOutput(BaseOutputModel):
    name: str


class SourceOutput(BaseOutputModel):
    name: str


class NoteOutput(BaseOutputModel):
    text: str
    melding_id: int
    user: UserOutput
    # Set on the note that records why a melding was reclassified, pointing at the classification
    # it was moved to. None for a note a Behandelaar wrote by hand.
    classification_id: int | None = Field(default=None)
    parent_note_id: int | None = Field(default=None)
    parent_note_text_snapshot: str | None = Field(default=None)
    parent_updated_at_snapshot: datetime | None = Field(default=None)


class MeldingServiceLevelObjectiveOutput(BaseModel):
    date_start: datetime
    days: int
    day_type: DaysType
    days_passed: int


class MeldingOutput(BaseOutputModel):
    public_id: str
    text: str
    state: str
    urgency: Literal[-1, 0, 1]
    classification: SimpleClassificationOutput | None = Field(default=None)
    service_level_objective: MeldingServiceLevelObjectiveOutput | None = Field(default=None)
    geo_location: GeoJson | None = Field(default=None)
    street: str | None = Field(default=None)
    house_number: int | None = Field(default=None)
    house_number_addition: str | None = Field(default=None)
    postal_code: str | None = Field(default=None)
    city: str | None = Field(default=None)
    email: EmailStr | None = Field(default=None)
    phone: PhoneNumber | None = Field(default=None)
    labels: list[LabelOutput] = Field(default_factory=list)
    source: SourceOutput | None = Field(default=None)


class MeldingWithTokenOutput(MeldingOutput):
    token: str


class MeldingCreateOutput(MeldingWithTokenOutput):
    pass


class MeldingUpdateOutput(MeldingWithTokenOutput):
    pass


class SimpleStaticFormOutput(BaseFormOutput):
    type: str


class StaticFormOutput(SimpleStaticFormOutput):
    components: list[
        Union[
            "StaticFormPanelComponentOutput",
            "StaticFormTextAreaComponentOutput",
            "StaticFormTextFieldInputComponentOutput",
            "StaticFormCheckboxComponentOutput",
            "StaticFormRadioComponentOutput",
            "StaticFormSelectComponentOutput",
        ]
    ]


class SimpleFormOutput(BaseFormOutput):
    id: int
    classification: int | None = None


class FormOutput(SimpleFormOutput):
    components: list[
        Union[
            "FormPanelComponentOutput",
            "FormTextAreaComponentOutput",
            "FormTextFieldInputComponentOutput",
            "FormCheckboxComponentOutput",
            "FormRadioComponentOutput",
            "FormSelectComponentOutput",
            "FormDateComponentOutput",
            "FormTimeComponentOutput",
        ]
    ]


class BaseFormPanelComponentOutput(BaseModel):
    model_config = ConfigDict(alias_generator=AliasGenerator(serialization_alias=to_camel))

    title: str
    label: str

    key: str
    type: str
    input: bool

    position: int


class StaticFormPanelComponentOutput(BaseFormPanelComponentOutput):
    components: list[
        Union[
            "StaticFormTextAreaComponentOutput",
            "StaticFormTextFieldInputComponentOutput",
            "StaticFormCheckboxComponentOutput",
            "StaticFormRadioComponentOutput",
            "StaticFormSelectComponentOutput",
        ]
    ]


class FormPanelComponentOutput(BaseFormPanelComponentOutput):
    components: list[
        Union[
            "FormTextAreaComponentOutput",
            "FormTextFieldInputComponentOutput",
            "FormCheckboxComponentOutput",
            "FormRadioComponentOutput",
            "FormSelectComponentOutput",
            "FormDateComponentOutput",
            "FormTimeComponentOutput",
        ]
    ]


class FormComponentOutputValidate(BaseModel):
    json_: Annotated[JSONLogic | None, Field(alias="json")] = None
    required: bool
    required_error_message: str | None


class BaseFormComponentOutput(BaseModel):
    model_config = ConfigDict(alias_generator=AliasGenerator(serialization_alias=to_camel))

    label: str
    description: str

    key: str
    type: str
    input: bool

    position: int

    validate_: FormComponentOutputValidate | None = Field(alias="validate", default=None)
    conditional: FormIOConditional | None = Field(default=None)


class StaticFormTextAreaComponentOutput(BaseFormComponentOutput):
    auto_expand: bool
    max_char_count: int | None


class StaticFormTextFieldInputComponentOutput(BaseFormComponentOutput): ...


class StaticFormCheckboxComponentOutput(BaseFormComponentOutput):
    values: list["FormComponentValueOutput"]


class StaticFormRadioComponentOutput(BaseFormComponentOutput):
    values: list["FormComponentValueOutput"]


class FormComponentValueOutput(BaseModel):
    label: str
    value: str
    position: int


class FormSelectComponentDataOutput(BaseModel):
    values: list[FormComponentValueOutput]


class StaticFormSelectComponentOutput(BaseFormComponentOutput):
    widget: str
    placeholder: str
    data: FormSelectComponentDataOutput


class FormTextAreaComponentOutput(StaticFormTextAreaComponentOutput):
    question: int


class FormTextFieldInputComponentOutput(StaticFormTextFieldInputComponentOutput):
    question: int


class FormCheckboxComponentOutput(StaticFormCheckboxComponentOutput):
    question: int


class FormRadioComponentOutput(StaticFormRadioComponentOutput):
    question: int


class FormSelectComponentOutput(StaticFormSelectComponentOutput):
    question: int


class FormDateComponentOutput(BaseFormComponentOutput):
    day_range: int
    question: int


class FormTimeComponentOutput(BaseFormComponentOutput):
    question: int


class AnswerOutput(BaseOutputModel):
    type: str
    original_question_text: str
    component_position: int | None = None
    panel_position: int | None = None


class TextAnswerOutput(AnswerOutput):
    text: str
    type: Literal[AnswerTypeEnum.text]


class TimeAnswerOutput(AnswerOutput):
    time: str | None
    type: Literal[AnswerTypeEnum.time]


class DateAnswerOutput(AnswerOutput):
    date: DateAnswerObject
    type: Literal[AnswerTypeEnum.date]


class ValueLabelAnswerOutput(AnswerOutput):
    values_and_labels: list[ValueLabelObject]
    type: Literal[AnswerTypeEnum.value_label]


AnswerOutputUnion = Annotated[
    TextAnswerOutput | TimeAnswerOutput | DateAnswerOutput | ValueLabelAnswerOutput,
    Field(discriminator="type"),
]


class QuestionOutput(BaseOutputModel):
    text: str


class TextAnswerQuestionOutput(TextAnswerOutput):
    question: QuestionOutput


class TimeAnswerQuestionOutput(TimeAnswerOutput):
    question: QuestionOutput


class DateAnswerQuestionOutput(DateAnswerOutput):
    question: QuestionOutput


class ValueLabelAnswerQuestionOutput(ValueLabelAnswerOutput):
    question: QuestionOutput


AnswerQuestionOutputUnion = Annotated[
    TextAnswerQuestionOutput | TimeAnswerQuestionOutput | DateAnswerQuestionOutput | ValueLabelAnswerQuestionOutput,
    Field(discriminator="type"),
]


class AttachmentOutput(BaseOutputModel):
    original_filename: str
    original_media_type: str
    user: UserOutput | None
    is_image: bool
    thumbnail: ThumbnailObject | None
    optimized: OptimizedMediaObject | None


class AssetOutput(BaseOutputModel):
    external_id: str
    label: str
    subtype: str


class StatesOutput(BaseModel):
    states: list[str]
