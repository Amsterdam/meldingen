import enum
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional, Union

from geoalchemy2 import Geometry, WKBElement
from meldingen_core.models import Answer as BaseAnswer
from meldingen_core.models import Asset as BaseAsset
from meldingen_core.models import AssetType as BaseAssetType
from meldingen_core.models import Attachment as BaseAttachment
from meldingen_core.models import Classification as BaseClassification
from meldingen_core.models import Form as BaseForm
from meldingen_core.models import Label as BaseLabel
from meldingen_core.models import Melding as BaseMelding
from meldingen_core.models import Note as BaseNote
from meldingen_core.models import Question as BaseQuestion
from meldingen_core.models import Source as BaseSource
from meldingen_core.models import User as BaseUser
from meldingen_core.statemachine import MeldingStates
from mp_fsm.statemachine import StateAware
from pydantic.alias_generators import to_snake
from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.ext.orderinglist import OrderingList, ordering_list
from sqlalchemy.orm import DeclarativeBase, Mapped, MappedAsDataclass, declared_attr, mapped_column, relationship

from meldingen.schemas.types import DaysType
from meldingen.utils import days_passed_since


class BaseDBModel(MappedAsDataclass, DeclarativeBase):
    id: Mapped[int] = mapped_column(init=False, primary_key=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), init=False, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), init=False, default=func.now(), onupdate=func.now()
    )

    @declared_attr.directive
    def __tablename__(cls) -> str:
        """Converts the __name__ of the Class to lowercase snakecase"""
        return to_snake(cls.__name__)


class AssetType(BaseDBModel, BaseAssetType):
    name: Mapped[str] = mapped_column(String, unique=True)
    class_name: Mapped[str] = mapped_column(String)
    arguments: Mapped[dict[str, Any]] = mapped_column(JSON)
    max_assets: Mapped[int] = mapped_column(Integer)


class Asset(BaseDBModel, BaseAsset):
    __table_args__ = (UniqueConstraint("external_id", "type_id"),)

    external_id: Mapped[str] = mapped_column(String)
    type_id: Mapped[int] = mapped_column(ForeignKey(AssetType.id), init=False)
    type: Mapped[AssetType] = relationship()
    label: Mapped[str] = mapped_column(String)
    subtype: Mapped[str] = mapped_column(String)


SERVICE_LEVEL_OBJECTIVE_DAY_TYPE_DEFAULT = DaysType.calendar_days
SERVICE_LEVEL_OBJECTIVE_DAYS_DEFAULT = 5
# We use this default for new classifications that do not have a specific service level objective text set.
# The field on the model is required but we don't want to force a specific value for every new classification, so we provide a default.
SERVICE_LEVEL_OBJECTIVE_TEXT_DEFAULT = "-"


class Classification(AsyncAttrs, BaseDBModel, BaseClassification):
    # Names are unique among non-deleted classifications only, so a name can be reused
    # once its classification has been (soft-)deleted.
    __table_args__ = (
        Index(
            "uq_classification_name_active",
            "name",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    name: Mapped[str] = mapped_column(String)

    # Service level objective is the concept that defines the expected response time for meldingen bound to this classification.
    service_level_objective_text: Mapped[str] = mapped_column(
        String, default=SERVICE_LEVEL_OBJECTIVE_TEXT_DEFAULT, server_default=SERVICE_LEVEL_OBJECTIVE_TEXT_DEFAULT
    )
    service_level_objective_days: Mapped[int] = mapped_column(
        Integer, default=SERVICE_LEVEL_OBJECTIVE_DAYS_DEFAULT, server_default=str(SERVICE_LEVEL_OBJECTIVE_DAYS_DEFAULT)
    )
    service_level_objective_day_type: Mapped[DaysType] = mapped_column(
        Enum(DaysType, name="service_level_objective_day_type"),
        default=DaysType.calendar_days,
        server_default=DaysType.calendar_days,
    )

    # Instructions that are passed to an LLM for automatic melding classification.
    instructions: Mapped[str | None] = mapped_column(String, nullable=True, default=None)
    form: Mapped[Optional["Form"]] = relationship(default=None, back_populates="classification")
    asset_type_id: Mapped[int | None] = mapped_column(ForeignKey(AssetType.id), default=None)
    asset_type: Mapped[AssetType | None] = relationship(default=None)
    # Soft-delete marker. A deleted classification is kept in the database so it stays
    # visible on the meldingen it was assigned to, but is no longer offered for new
    # classifications (see ClassificationRepository).
    deleted_at: Mapped[datetime | None] = mapped_column(init=False, default=None)


asset_melding = Table(
    "asset_melding",
    BaseDBModel.metadata,
    Column("asset_id", Integer, ForeignKey(Asset.id), primary_key=True),
    Column("melding_id", Integer, ForeignKey("melding.id"), primary_key=True),
)


class Label(BaseDBModel, BaseLabel):
    name: Mapped[str] = mapped_column(String, unique=True)
    meldingen: Mapped[list["Melding"]] = relationship(
        "Melding", secondary="label_melding", back_populates="labels", init=False
    )


label_melding = Table(
    "label_melding",
    BaseDBModel.metadata,
    Column("label_id", Integer, ForeignKey(Label.id), primary_key=True),
    Column("melding_id", Integer, ForeignKey("melding.id"), primary_key=True),
)


class Source(BaseDBModel, BaseSource):
    name: Mapped[str] = mapped_column(String, unique=True)


@dataclass
class MeldingServiceLevelObjective:
    date_start: datetime
    days: int
    day_type: DaysType

    @property
    def days_passed(self) -> int:
        return days_passed_since(self.date_start.date(), None, days_type=self.day_type)


class Melding(AsyncAttrs, BaseDBModel, BaseMelding, StateAware):
    __table_args__ = (CheckConstraint("urgency in (-1, 0, 1)", name="ck_melding_urgency"),)

    public_id: Mapped[str] = mapped_column(String(), unique=True, init=False)
    text: Mapped[str] = mapped_column(String)
    state: Mapped[str] = mapped_column(String, default=MeldingStates.NEW)
    urgency: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    classification_id: Mapped[int | None] = mapped_column(ForeignKey("classification.id"), default=None)
    classification: Mapped[Classification] = relationship(default=None, lazy="joined")
    classifier_adapter_result_initial: Mapped[str | None] = mapped_column(String, default=None)
    token: Mapped[str | None] = mapped_column(String, default=None)
    token_expires: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), default=None)
    attachments: Mapped[list["Attachment"]] = relationship(
        cascade="save-update, merge, delete, delete-orphan",
        back_populates="melding",
        default_factory=list,
    )
    geo_location: Mapped[WKBElement | None] = mapped_column(
        Geometry(geometry_type="GEOMETRY", srid=4326),
        default=None,  # WGS84
    )
    street: Mapped[str | None] = mapped_column(String, default=None)
    house_number: Mapped[int | None] = mapped_column(Integer, default=None)
    house_number_addition: Mapped[str | None] = mapped_column(String, default=None)
    postal_code: Mapped[str | None] = mapped_column(String(16), default=None)
    city: Mapped[str | None] = mapped_column(String, default=None)
    email: Mapped[str | None] = mapped_column(String(254), default=None)
    phone: Mapped[str | None] = mapped_column(String(50), default=None)
    assets: Mapped[list[Asset]] = relationship(secondary=asset_melding, default_factory=list)
    answers: Mapped[list["Answer"]] = relationship(
        "Answer", back_populates="melding", cascade="save-update, merge, delete, delete-orphan", default_factory=list
    )
    labels: Mapped[list[Label]] = relationship(
        secondary=label_melding, back_populates="meldingen", default_factory=list
    )
    source_id: Mapped[int | None] = mapped_column(ForeignKey("source.id"), default=None)
    source: Mapped[Source | None] = relationship(default=None, lazy="joined")

    @property
    def service_level_objective(self) -> MeldingServiceLevelObjective:
        return MeldingServiceLevelObjective(
            days=self.classification.service_level_objective_days,
            day_type=self.classification.service_level_objective_day_type,
            date_start=self.created_at,
        )


user_group = Table(
    "user_group",
    BaseDBModel.metadata,
    Column("user_id", Integer, ForeignKey("user.id"), primary_key=True),
    Column("group_id", Integer, ForeignKey("group.id"), primary_key=True),
)


class User(BaseDBModel, BaseUser):
    username: Mapped[str] = mapped_column(String(320), unique=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    groups: Mapped[list["Group"]] = relationship(
        secondary=user_group, back_populates="users", lazy="joined", default_factory=list
    )


class Group(BaseDBModel):
    name: Mapped[str] = mapped_column(unique=True)
    users: Mapped[list[User]] = relationship(secondary=user_group, back_populates="groups", default_factory=list)


# Form


class FormIoComponentTypeEnum(enum.StrEnum):
    """The value of the type field"""

    panel = "panel"
    text_area = "textarea"
    text_field = "textfield"
    checkbox = "selectboxes"
    radio = "radio"
    select = "select"
    date = "date"
    time = "time"


class FormIoComponent(AsyncAttrs, BaseDBModel):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "form_io_component"

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_on": "type",
        }

    # Form.io attr's
    label: Mapped[str] = mapped_column(String(), nullable=True)
    key: Mapped[str] = mapped_column(String())

    @declared_attr.directive
    def __table_args__(cls) -> tuple[CheckConstraint, ...] | dict[str, bool]:
        return (
            CheckConstraint("form_id IS NULL OR static_form_id IS NULL", name="only_form_or_static_form_constraint"),
        )

    description: Mapped[str] = mapped_column(String(), nullable=True, default=None)
    type: Mapped[str] = mapped_column(
        Enum(FormIoComponentTypeEnum, name="form_io_component_type"), default=FormIoComponentTypeEnum.text_area
    )
    input: Mapped[bool] = mapped_column(Boolean(), default=True)

    # Internal attr's
    form_id: Mapped[int | None] = mapped_column(ForeignKey("form.id"), default=None, nullable=True)
    form: Mapped[Union["Form", None]] = relationship(
        cascade="save-update, merge, delete",
        back_populates="components",
        default=None,
    )

    static_form_id: Mapped[int | None] = mapped_column(ForeignKey("static_form.id"), default=None, nullable=True)
    static_form: Mapped[Union["StaticForm", None]] = relationship(
        cascade="save-update, merge, delete",
        back_populates="components",
        default=None,
    )

    # Used to keep the order of the components correct
    position: Mapped[int] = mapped_column(Integer(), nullable=False, default=1)

    parent_id: Mapped[int | None] = mapped_column(ForeignKey("form_io_component.id"), default=None, nullable=True)
    parent: Mapped[Optional["FormIoPanelComponent"]] = relationship(
        cascade="save-update, merge, delete",
        back_populates="components",
        default=None,
        remote_side="FormIoPanelComponent.id",
    )


class FormIoPanelComponent(FormIoComponent):
    @declared_attr.directive
    def __table_args__(cls) -> dict[str, bool]:
        return {"extend_existing": True}

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_identity": FormIoComponentTypeEnum.panel,
        }

    title: Mapped[str] = mapped_column(String(), default=None, nullable=True)

    components: Mapped[OrderingList[FormIoComponent]] = relationship(
        cascade="save-update, merge, delete, delete-orphan",
        back_populates="parent",
        default_factory=list,
        order_by="FormIoComponent.position",
        collection_class=ordering_list(attr="position", count_from=1),
    )


class FormIoQuestionComponent(FormIoComponent):
    @declared_attr.directive
    def __table_args__(cls) -> dict[str, bool]:
        return {"extend_existing": True}

    question_id: Mapped[int | None] = mapped_column(ForeignKey("question.id", ondelete="SET NULL"), default=None)
    jsonlogic: Mapped[str | None] = mapped_column(String(), nullable=True, default=None)
    required: Mapped[bool] = mapped_column(Boolean(), nullable=True, default=None)
    required_error_message: Mapped[str | None] = mapped_column(String(), nullable=True, default=None)
    conditional: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True, default=None)

    @declared_attr
    def question(self) -> Mapped[Union["Question", None]]:
        return relationship("Question", back_populates="component", default=None)

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {"polymorphic_abstract": True}


class FormIoTextAreaComponent(FormIoQuestionComponent):
    @declared_attr.directive
    def __table_args__(cls) -> dict[str, bool]:
        return {"extend_existing": True}

    auto_expand: Mapped[bool] = mapped_column(Boolean(), nullable=True, default=None)
    max_char_count: Mapped[int | None] = mapped_column(Integer(), nullable=True, default=None)

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_identity": FormIoComponentTypeEnum.text_area,
        }


class FormIoTextFieldComponent(FormIoQuestionComponent):
    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_identity": FormIoComponentTypeEnum.text_field,
        }


class BaseFormIoValuesComponent(FormIoQuestionComponent):
    """
    Base class for all form.io components that can have "values"
    """

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {"polymorphic_abstract": True}

    values: Mapped[OrderingList["FormIoComponentValue"]] = relationship(
        cascade="save-update, merge, delete, delete-orphan",
        back_populates="component",
        default_factory=list,
        order_by="FormIoComponentValue.position",
        collection_class=ordering_list(attr="position", count_from=1),
    )


class FormIoCheckBoxComponent(BaseFormIoValuesComponent):
    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_identity": FormIoComponentTypeEnum.checkbox,
        }


class FormIoRadioComponent(BaseFormIoValuesComponent):
    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_identity": FormIoComponentTypeEnum.radio,
        }


class BaseFormIoComponentValue(MappedAsDataclass):
    label: Mapped[str] = mapped_column(String())
    value: Mapped[str] = mapped_column(String())

    # Used to keep the order of the values correct
    position: Mapped[int] = mapped_column(Integer(), nullable=False, default=1)


class FormIoSelectComponentData(AsyncAttrs, BaseDBModel):
    component_id: Mapped[int] = mapped_column(ForeignKey("form_io_component.id"), init=False)
    component: Mapped[Optional["FormIoSelectComponent"]] = relationship(
        cascade="save-update, merge, delete",
        back_populates="data",
        default=None,
    )
    values: Mapped[OrderingList["FormIoSelectComponentValue"]] = relationship(
        cascade="save-update, merge, delete, delete-orphan",
        back_populates="data",
        default_factory=list,
        order_by="FormIoSelectComponentValue.position",
        collection_class=ordering_list(attr="position", count_from=1),
    )


class FormIoSelectComponentValue(BaseDBModel, BaseFormIoComponentValue):
    data_id: Mapped[int] = mapped_column(ForeignKey("form_io_select_component_data.id"), init=False)
    data: Mapped["FormIoSelectComponentData"] = relationship(
        cascade="save-update, merge, delete", back_populates="values", default=None
    )


class FormIoSelectComponent(FormIoQuestionComponent):
    @declared_attr.directive
    def __table_args__(cls) -> dict[str, bool]:
        return {"extend_existing": True}

    widget: Mapped[str] = mapped_column(String(), nullable=True, default=None)
    placeholder: Mapped[str] = mapped_column(String(), nullable=True, default=None)
    data: Mapped[FormIoSelectComponentData] = relationship(
        cascade="save-update, merge, delete, delete-orphan", back_populates="component", default=None
    )

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_identity": FormIoComponentTypeEnum.select,
        }


class FormIoComponentValue(BaseDBModel, BaseFormIoComponentValue):
    component_id: Mapped[int | None] = mapped_column(ForeignKey("form_io_component.id"), default=None, nullable=True)
    component: Mapped[BaseFormIoValuesComponent | None] = relationship(
        cascade="save-update, merge, delete",
        back_populates="values",
        default=None,
    )


class FormIoDateComponent(FormIoQuestionComponent):
    # A component that allows the user to select a date in the past or today.
    @declared_attr.directive
    def __table_args__(cls) -> dict[str, bool]:
        return {"extend_existing": True}

    """
    The amount of days a date in the past can be selected from today.
    For example, if today is 2024-01-10 and day_range is 7, the user can select dates from 2024-01-03 to 2024-01-10.
    """
    day_range: Mapped[int | None] = mapped_column(Integer(), nullable=True, default=None)

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_identity": FormIoComponentTypeEnum.date,
        }


class FormIoTimeComponent(FormIoQuestionComponent):
    # A component that allows the user to select a time of day.
    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_identity": FormIoComponentTypeEnum.time,
        }


class FormIoFormDisplayEnum(enum.StrEnum):
    """The value of the display field on the form can be one of the following:
    - form
    - wizard
    - pdf
    """

    form = "form"
    wizard = "wizard"
    pdf = "pdf"


class Form(AsyncAttrs, BaseDBModel, BaseForm):
    title: Mapped[str] = mapped_column(String())

    classification_id: Mapped[int | None] = mapped_column(ForeignKey("classification.id"), default=None, unique=True)
    classification: Mapped[Classification | None] = relationship(default=None, back_populates="form")

    questions: Mapped[list["Question"]] = relationship(
        cascade="save-update, merge, delete, delete-orphan", back_populates="form", default_factory=list, init=False
    )

    # FormIo implementation
    display: Mapped[str] = mapped_column(
        Enum(FormIoFormDisplayEnum, name="form_io_form_display"), default=FormIoFormDisplayEnum.form
    )

    components: Mapped[OrderingList["FormIoComponent"]] = relationship(
        cascade="save-update, merge, delete, delete-orphan",
        back_populates="form",
        default_factory=list,
        order_by="FormIoComponent.position",
        collection_class=ordering_list(attr="position", count_from=1),
    )


class StaticFormTypeEnum(enum.StrEnum):
    primary = "primary"
    attachments = "attachments"
    contact = "contact"


class StaticForm(AsyncAttrs, BaseDBModel):
    type: Mapped[str] = mapped_column(Enum(StaticFormTypeEnum, name="static_form_type"), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String())

    # FormIo implementation
    display: Mapped[str] = mapped_column(
        Enum(FormIoFormDisplayEnum, name="form_io_form_display"), default=FormIoFormDisplayEnum.form
    )

    components: Mapped[OrderingList["FormIoComponent"]] = relationship(
        cascade="save-update, merge, delete, delete-orphan",
        back_populates="static_form",
        default_factory=list,
        order_by="FormIoComponent.position",
        collection_class=ordering_list(attr="position", count_from=1),
    )


class Question(AsyncAttrs, BaseDBModel, BaseQuestion):
    text: Mapped[str] = mapped_column(String())

    form_id: Mapped[int | None] = mapped_column(ForeignKey("form.id", ondelete="SET NULL"), default=None)
    form: Mapped[Form | None] = relationship(default=None)

    component: Mapped[FormIoQuestionComponent | None] = relationship(default=None)


class AnswerTypeEnum(enum.StrEnum):
    text = "text"
    time = "time"
    date = "date"
    value_label = "value_label"


# Mapping from FormIoComponentTypeEnum to AnswerTypeEnum
FormIoComponentToAnswerTypeMap = {
    FormIoComponentTypeEnum.text_area: AnswerTypeEnum.text,
    FormIoComponentTypeEnum.text_field: AnswerTypeEnum.text,
    FormIoComponentTypeEnum.time: AnswerTypeEnum.time,
    FormIoComponentTypeEnum.date: AnswerTypeEnum.date,
    FormIoComponentTypeEnum.checkbox: AnswerTypeEnum.value_label,
    FormIoComponentTypeEnum.radio: AnswerTypeEnum.value_label,
    FormIoComponentTypeEnum.select: AnswerTypeEnum.value_label,
}


class Answer(AsyncAttrs, BaseAnswer, BaseDBModel, kw_only=True):
    """This class uses kw_only to bypass the issue where fields with default values
    cannot come before fields without default values in the generated __init__ method."""

    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "answer"

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_on": "type",
            "polymorphic_abstract": True,
        }

    question_id: Mapped[int] = mapped_column(ForeignKey("question.id"), init=False)
    question: Mapped[Question] = relationship()

    melding_id: Mapped[int] = mapped_column(ForeignKey("melding.id"), init=False)
    melding: Mapped[Melding] = relationship(back_populates="answers", default_factory=list)
    type: Mapped[str] = mapped_column(Enum(AnswerTypeEnum, name="answer_type"), default=AnswerTypeEnum.text)
    original_question_text: Mapped[str] = mapped_column(String(), nullable=True, default=None)
    component_position: Mapped[int | None] = mapped_column(Integer(), nullable=True, default=None)
    panel_position: Mapped[int | None] = mapped_column(Integer(), nullable=True, default=None)


class TextAnswer(Answer):
    @declared_attr.directive
    def __table_args__(cls) -> dict[str, bool]:
        return {"extend_existing": True}

    text: Mapped[str] = mapped_column(String(), nullable=True)

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_identity": AnswerTypeEnum.text,
        }


class TimeAnswer(Answer):
    """Answer type for time values. Stored as hh:mm string,
    because it's only used as a simple display of the user's input"""

    @declared_attr.directive
    def __table_args__(cls) -> dict[str, bool]:
        return {"extend_existing": True}

    time: Mapped[str | None] = mapped_column(String(), nullable=True)

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_identity": AnswerTypeEnum.time,
        }


class DateAnswer(Answer):
    """Answer type for date component saved as a JSON object
    with value, label and converted_date as keys"""

    @declared_attr.directive
    def __table_args__(cls) -> dict[str, bool]:
        return {"extend_existing": True}

    date: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=True)

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_identity": AnswerTypeEnum.date,
        }


class ValueLabelAnswer(Answer):
    """Answer type for components with value/label pairs like
    select, radio and checkbox components. Stored as a list of objects
    f.e. [{"value": "option1", "label": "Option 1"}, ...]"""

    @declared_attr.directive
    def __table_args__(cls) -> dict[str, bool]:
        return {"extend_existing": True}

    values_and_labels: Mapped[list[dict[str, str]]] = mapped_column(JSON, nullable=True)

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        return {
            "polymorphic_identity": AnswerTypeEnum.value_label,
        }


class Attachment(AsyncAttrs, BaseDBModel, BaseAttachment):
    file_path: Mapped[str] = mapped_column(String(), init=False)
    original_filename: Mapped[str] = mapped_column(String())
    original_media_type: Mapped[str] = mapped_column(String())

    melding_id: Mapped[int] = mapped_column(ForeignKey("melding.id"), init=False)
    melding: Mapped[Melding] = relationship()

    optimized_path: Mapped[str | None] = mapped_column(String(), default=None)
    optimized_media_type: Mapped[str | None] = mapped_column(String(), default=None)
    thumbnail_path: Mapped[str | None] = mapped_column(String(), default=None)
    thumbnail_media_type: Mapped[str | None] = mapped_column(String(), default=None)

    user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"), init=False, default=None)
    user: Mapped[User | None] = relationship(default=None)

    @property
    def is_image(self) -> bool:
        return self.original_media_type.startswith("image/")

    @property
    def has_thumbnail(self) -> bool:
        return self.thumbnail_path is not None and self.thumbnail_media_type is not None

    @property
    def has_optimized(self) -> bool:
        return self.optimized_path is not None and self.optimized_media_type is not None

    @property
    def optimized_file_name(self) -> str | None:
        if self.optimized_path is None:
            return None
        return self.optimized_path.split("/")[-1]

    @property
    def thumbnail_file_name(self) -> str | None:
        if self.thumbnail_path is None:
            return None
        return self.thumbnail_path.split("/")[-1]


class Note(AsyncAttrs, BaseDBModel, BaseNote):
    """A free-form note that a Behandelaar can add to a melding. The text is stored as
    markdown (rendered plain text is limited to 1000 characters, see schemas.input.NoteInput)."""

    text: Mapped[str] = mapped_column(String())

    melding_id: Mapped[int] = mapped_column(ForeignKey("melding.id"), init=False)
    melding: Mapped[Melding] = relationship()

    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), init=False)

    # Always JOIN the User, since we always need to communicate user data, such as email address.
    user: Mapped[User] = relationship(lazy="joined")

    # Set on the note that records why a melding was reclassified: it points at the classification
    # the melding was moved to, so the reason is shown next to the classification it argues for.
    # None for a note a Behandelaar wrote by hand.
    classification_id: Mapped[int | None] = mapped_column(ForeignKey("classification.id"), init=False, default=None)
    classification: Mapped[Classification | None] = relationship(default=None)

    parent_note_id: Mapped[int | None] = mapped_column(ForeignKey("note.id"), init=False, default=None)
    parent_note: Mapped[Optional["Note"]] = relationship(default=None, remote_side="Note.id")
    # Stores a snapshot of the parent note's text at the time this note was created.
    parent_note_text_snapshot: Mapped[str | None] = mapped_column(String(), default=None)
    # Stores a snapshot of the parent note's update time at the time this note was created.
    parent_updated_at_snapshot: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class LlmEvalRunStatus(enum.StrEnum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class LlmEvalRun(BaseDBModel):
    status: Mapped[LlmEvalRunStatus] = mapped_column(
        Enum(LlmEvalRunStatus, name="llm_eval_run_status"),
        index=True,
        default=LlmEvalRunStatus.pending,
    )
    request_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default_factory=dict)
    results: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default_factory=list)
    total: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    errored: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(String, nullable=True, default=None)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    created_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("user.id", ondelete="SET NULL"), nullable=True, default=None
    )
