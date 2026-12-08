import json
from collections.abc import Sequence

from meldingen.location import LocationOutputTransformer
from meldingen.models import (
    Answer,
    Asset,
    AssetType,
    Attachment,
    BaseFormIoValuesComponent,
    Classification,
    DateAnswer,
    Form,
    FormIoCheckBoxComponent,
    FormIoComponent,
    FormIoDateComponent,
    FormIoPanelComponent,
    FormIoQuestionComponent,
    FormIoRadioComponent,
    FormIoSelectComponent,
    FormIoSelectComponentData,
    FormIoTextAreaComponent,
    FormIoTextFieldComponent,
    FormIoTimeComponent,
    Label,
    Melding,
    Note,
    Source,
    StaticForm,
    TextAnswer,
    TimeAnswer,
    ValueLabelAnswer,
)
from meldingen.schemas.output import (
    AnswerOutputUnion,
    AnswerQuestionOutputUnion,
    AssetOutput,
    AssetTypeOutput,
    AttachmentOutput,
    BaseFormComponentOutput,
    DateAnswerOutput,
    DateAnswerQuestionOutput,
    FormCheckboxComponentOutput,
    FormComponentOutputValidate,
    FormComponentValueOutput,
    FormDateComponentOutput,
    FormOutput,
    FormPanelComponentOutput,
    FormRadioComponentOutput,
    FormSelectComponentDataOutput,
    FormSelectComponentOutput,
    FormTextAreaComponentOutput,
    FormTextFieldInputComponentOutput,
    FormTimeComponentOutput,
    LabelOutput,
    MeldingCreateOutput,
    MeldingOutput,
    MeldingServiceLevelObjectiveOutput,
    MeldingUpdateOutput,
    NoteOutput,
    QuestionOutput,
    SimpleClassificationOutput,
    SimpleFormOutput,
    SimpleStaticFormOutput,
    SourceOutput,
    StatesOutput,
    StaticFormCheckboxComponentOutput,
    StaticFormOutput,
    StaticFormPanelComponentOutput,
    StaticFormRadioComponentOutput,
    StaticFormSelectComponentOutput,
    StaticFormTextAreaComponentOutput,
    StaticFormTextFieldInputComponentOutput,
    TextAnswerOutput,
    TextAnswerQuestionOutput,
    TimeAnswerOutput,
    TimeAnswerQuestionOutput,
    UserOutput,
    ValueLabelAnswerOutput,
    ValueLabelAnswerQuestionOutput,
)
from meldingen.schemas.types import OptimizedMediaObject, ThumbnailObject


class ValidateAdder:
    async def __call__(self, component: FormIoQuestionComponent, output: BaseFormComponentOutput) -> None:
        required = await component.awaitable_attrs.required
        required_error_message = await component.awaitable_attrs.required_error_message

        if required is None:
            required = False

        if required is False:
            required_error_message = None

        jsonlogic = await component.awaitable_attrs.jsonlogic
        if jsonlogic is not None:
            output.validate_ = FormComponentOutputValidate.model_validate_json(
                f'{{"json": {jsonlogic}, "required": {"true" if required else "false"}, "required_error_message": {json.dumps(required_error_message) if required_error_message else "null"} }}'
            )
        else:
            output.validate_ = FormComponentOutputValidate(
                required=required, required_error_message=required_error_message
            )


class StaticFormTextAreaComponentOutputFactory:
    _add_validate: ValidateAdder

    def __init__(self, validate_adder: ValidateAdder):
        self._add_validate = validate_adder

    async def __call__(self, component: FormIoTextAreaComponent) -> StaticFormTextAreaComponentOutput:
        output = StaticFormTextAreaComponentOutput(
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            auto_expand=await component.awaitable_attrs.auto_expand,
            max_char_count=component.max_char_count,
            position=component.position,
        )

        await self._add_validate(component, output)

        return output


class StaticFormTextFieldInputComponentOutputFactory:
    _add_validate: ValidateAdder

    def __init__(self, validate_adder: ValidateAdder):
        self._add_validate = validate_adder

    async def __call__(self, component: FormIoTextFieldComponent) -> StaticFormTextFieldInputComponentOutput:
        output = StaticFormTextFieldInputComponentOutput(
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            position=component.position,
        )

        await self._add_validate(component, output)

        return output


class FormComponentValueOutputFactory:
    async def __call__(
        self, component: BaseFormIoValuesComponent | FormIoSelectComponentData
    ) -> list[FormComponentValueOutput]:
        return [
            FormComponentValueOutput(label=value.label, value=value.value, position=value.position)
            for value in await component.awaitable_attrs.values
        ]


class FormSelectComponentDataOutputFactory:
    _values: FormComponentValueOutputFactory

    def __init__(self, values_factory: FormComponentValueOutputFactory):
        self._values = values_factory

    async def __call__(self, component: FormIoSelectComponent) -> FormSelectComponentDataOutput:
        return FormSelectComponentDataOutput(values=await self._values(await component.awaitable_attrs.data))


class StaticFormCheckboxComponentOutputFactory:
    _values: FormComponentValueOutputFactory
    _add_validate: ValidateAdder

    def __init__(self, values_factory: FormComponentValueOutputFactory, validate_adder: ValidateAdder) -> None:
        self._values = values_factory
        self._add_validate = validate_adder

    async def __call__(self, component: FormIoCheckBoxComponent) -> StaticFormCheckboxComponentOutput:
        output = StaticFormCheckboxComponentOutput(
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            position=component.position,
            values=await self._values(component),
        )

        await self._add_validate(component, output)

        return output


class StaticFormRadioComponentOutputFactory:
    _values: FormComponentValueOutputFactory
    _add_validate: ValidateAdder

    def __init__(self, values_factory: FormComponentValueOutputFactory, validate_adder: ValidateAdder) -> None:
        self._values = values_factory
        self._add_validate = validate_adder

    async def __call__(self, component: FormIoRadioComponent) -> StaticFormRadioComponentOutput:
        output = StaticFormRadioComponentOutput(
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            position=component.position,
            values=await self._values(component),
        )

        await self._add_validate(component, output)

        return output


class StaticFormSelectComponentOutputFactory:
    _data: FormSelectComponentDataOutputFactory
    _add_validate: ValidateAdder

    def __init__(self, data_factory: FormSelectComponentDataOutputFactory, validate_adder: ValidateAdder) -> None:
        self._data = data_factory
        self._add_validate = validate_adder

    async def __call__(self, component: FormIoSelectComponent) -> StaticFormSelectComponentOutput:
        output = StaticFormSelectComponentOutput(
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            position=component.position,
            widget=await component.awaitable_attrs.widget,
            placeholder=component.placeholder,
            data=await self._data(component),
        )

        await self._add_validate(component, output)

        return output


class StaticFormComponentOutputFactory:
    _text_area_component: StaticFormTextAreaComponentOutputFactory
    _text_field_component: StaticFormTextFieldInputComponentOutputFactory
    _checkbox_component: StaticFormCheckboxComponentOutputFactory
    _radio_component: StaticFormRadioComponentOutputFactory
    _select_component: StaticFormSelectComponentOutputFactory

    def __init__(
        self,
        text_area_factory: StaticFormTextAreaComponentOutputFactory,
        text_field_factory: StaticFormTextFieldInputComponentOutputFactory,
        checkbox_factory: StaticFormCheckboxComponentOutputFactory,
        radio_factory: StaticFormRadioComponentOutputFactory,
        select_factory: StaticFormSelectComponentOutputFactory,
    ):
        self._text_area_component = text_area_factory
        self._text_field_component = text_field_factory
        self._checkbox_component = checkbox_factory
        self._radio_component = radio_factory
        self._select_component = select_factory

    async def __call__(
        self, components: list[FormIoComponent]
    ) -> list[
        StaticFormPanelComponentOutput
        | StaticFormTextAreaComponentOutput
        | StaticFormTextFieldInputComponentOutput
        | StaticFormCheckboxComponentOutput
        | StaticFormRadioComponentOutput
        | StaticFormSelectComponentOutput
    ]:
        output_components: list[
            StaticFormPanelComponentOutput
            | StaticFormTextAreaComponentOutput
            | StaticFormTextFieldInputComponentOutput
            | StaticFormCheckboxComponentOutput
            | StaticFormRadioComponentOutput
            | StaticFormSelectComponentOutput
        ] = []
        for component in components:
            if isinstance(component, FormIoPanelComponent):
                output_components.append(await self._panel_component(component))
            elif isinstance(component, FormIoTextAreaComponent):
                output_components.append(await self._text_area_component(component))
            elif isinstance(component, FormIoTextFieldComponent):
                output_components.append(await self._text_field_component(component))
            elif isinstance(component, FormIoCheckBoxComponent):
                output_components.append(await self._checkbox_component(component))
            elif isinstance(component, FormIoRadioComponent):
                output_components.append(await self._radio_component(component))
            elif isinstance(component, FormIoSelectComponent):
                output_components.append(await self._select_component(component))

        return output_components

    async def _panel_component(self, component: FormIoPanelComponent) -> StaticFormPanelComponentOutput:
        children = await component.awaitable_attrs.components
        children_output = await self.__call__(children)

        return StaticFormPanelComponentOutput(
            title=await component.awaitable_attrs.title,
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            position=component.position,
            components=children_output,
        )


class StaticFormOutputFactory:
    _components: StaticFormComponentOutputFactory

    def __init__(self, components_factory: StaticFormComponentOutputFactory) -> None:
        self._components = components_factory

    async def __call__(self, static_form: StaticForm) -> StaticFormOutput:
        components = await static_form.awaitable_attrs.components

        return StaticFormOutput(
            id=static_form.id,
            type=str(static_form.type),
            title=static_form.title,
            display=static_form.display,
            components=await self._components(components),
            created_at=static_form.created_at,
            updated_at=static_form.updated_at,
        )


class SimpleStaticFormOutputFactory:
    async def __call__(self, static_form: StaticForm) -> SimpleStaticFormOutput:
        return SimpleStaticFormOutput(
            id=static_form.id,
            type=str(static_form.type),
            title=static_form.title,
            display=static_form.display,
            created_at=static_form.created_at,
            updated_at=static_form.updated_at,
        )


class FormTextAreaComponentOutputFactory:
    _add_validate: ValidateAdder

    def __init__(self, validate_adder: ValidateAdder):
        self._add_validate = validate_adder

    async def __call__(self, component: FormIoTextAreaComponent) -> FormTextAreaComponentOutput:
        question = await component.awaitable_attrs.question

        output = FormTextAreaComponentOutput(
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            auto_expand=component.auto_expand,
            max_char_count=component.max_char_count,
            position=component.position,
            question=question.id,
            conditional=component.conditional,
        )

        await self._add_validate(component, output)

        return output


class FormTextFieldInputComponentOutputFactory:
    _add_validate: ValidateAdder

    def __init__(self, validate_adder: ValidateAdder):
        self._add_validate = validate_adder

    async def __call__(self, component: FormIoTextFieldComponent) -> FormTextFieldInputComponentOutput:
        question = await component.awaitable_attrs.question

        output = FormTextFieldInputComponentOutput(
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            position=component.position,
            question=question.id,
            conditional=component.conditional,
        )

        await self._add_validate(component, output)

        return output


class FormCheckboxComponentOutputFactory:
    _values: FormComponentValueOutputFactory
    _add_validate: ValidateAdder

    def __init__(self, values_factory: FormComponentValueOutputFactory, validate_adder: ValidateAdder):
        self._values = values_factory
        self._add_validate = validate_adder

    async def __call__(self, component: FormIoCheckBoxComponent) -> FormCheckboxComponentOutput:
        question = await component.awaitable_attrs.question

        output = FormCheckboxComponentOutput(
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            position=component.position,
            values=await self._values(component),
            question=question.id,
            conditional=component.conditional,
        )

        await self._add_validate(component, output)

        return output


class FormRadioComponentOutputFactory:
    _values: FormComponentValueOutputFactory
    _add_validate: ValidateAdder

    def __init__(self, values_factory: FormComponentValueOutputFactory, validate_adder: ValidateAdder):
        self._values = values_factory
        self._add_validate = validate_adder

    async def __call__(self, component: FormIoRadioComponent) -> FormRadioComponentOutput:
        question = await component.awaitable_attrs.question

        output = FormRadioComponentOutput(
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            position=component.position,
            values=await self._values(component),
            question=question.id,
            conditional=component.conditional,
        )

        await self._add_validate(component, output)

        return output


class FormSelectComponentOutputFactory:
    _data: FormSelectComponentDataOutputFactory
    _add_validate: ValidateAdder

    def __init__(self, data_factory: FormSelectComponentDataOutputFactory, validate_adder: ValidateAdder):
        self._data = data_factory
        self._add_validate = validate_adder

    async def __call__(self, component: FormIoSelectComponent) -> FormSelectComponentOutput:
        question = await component.awaitable_attrs.question

        output = FormSelectComponentOutput(
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            position=component.position,
            widget=component.widget,
            placeholder=component.placeholder,
            data=await self._data(component),
            question=question.id,
            conditional=component.conditional,
        )

        await self._add_validate(component, output)

        return output


class FormDateComponentOutputFactory:
    _add_validate: ValidateAdder

    def __init__(self, validate_adder: ValidateAdder):
        self._add_validate = validate_adder

    async def __call__(self, component: FormIoDateComponent) -> FormDateComponentOutput:
        question = await component.awaitable_attrs.question

        output = FormDateComponentOutput(
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            position=component.position,
            question=question.id,
            conditional=component.conditional,
            day_range=component.day_range,
        )

        await self._add_validate(component, output)

        return output


class FormTimeComponentOutputFactory:
    _add_validate: ValidateAdder

    def __init__(self, validate_adder: ValidateAdder):
        self._add_validate = validate_adder

    async def __call__(self, component: FormIoTimeComponent) -> FormTimeComponentOutput:
        question = await component.awaitable_attrs.question

        output = FormTimeComponentOutput(
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            position=component.position,
            question=question.id,
            conditional=component.conditional,
        )

        await self._add_validate(component, output)

        return output


class FormComponentOutputFactory:
    _text_area_component: FormTextAreaComponentOutputFactory
    _text_field_component: FormTextFieldInputComponentOutputFactory
    _checkbox_component: FormCheckboxComponentOutputFactory
    _radio_component: FormRadioComponentOutputFactory
    _select_component: FormSelectComponentOutputFactory
    _date_component: FormDateComponentOutputFactory
    _time_component: FormTimeComponentOutputFactory

    def __init__(
        self,
        text_area_factory: FormTextAreaComponentOutputFactory,
        text_field_factory: FormTextFieldInputComponentOutputFactory,
        checkbox_factory: FormCheckboxComponentOutputFactory,
        radio_factory: FormRadioComponentOutputFactory,
        select_factory: FormSelectComponentOutputFactory,
        date_factory: FormDateComponentOutputFactory,
        time_factory: FormTimeComponentOutputFactory,
    ):
        self._text_area_component = text_area_factory
        self._text_field_component = text_field_factory
        self._checkbox_component = checkbox_factory
        self._radio_component = radio_factory
        self._select_component = select_factory
        self._date_component = date_factory
        self._time_component = time_factory

    async def __call__(
        self, components: list[FormIoComponent]
    ) -> list[
        FormPanelComponentOutput
        | FormTextAreaComponentOutput
        | FormTextFieldInputComponentOutput
        | FormCheckboxComponentOutput
        | FormRadioComponentOutput
        | FormSelectComponentOutput
        | FormDateComponentOutput
        | FormTimeComponentOutput
    ]:
        output_components: list[
            FormPanelComponentOutput
            | FormTextAreaComponentOutput
            | FormTextFieldInputComponentOutput
            | FormCheckboxComponentOutput
            | FormRadioComponentOutput
            | FormSelectComponentOutput
            | FormDateComponentOutput
            | FormTimeComponentOutput
        ] = []
        for component in components:
            if isinstance(component, FormIoPanelComponent):
                output_components.append(await self._panel_component(component))
            elif isinstance(component, FormIoTextAreaComponent):
                output_components.append(await self._text_area_component(component))
            elif isinstance(component, FormIoTextFieldComponent):
                output_components.append(await self._text_field_component(component))
            elif isinstance(component, FormIoCheckBoxComponent):
                output_components.append(await self._checkbox_component(component))
            elif isinstance(component, FormIoRadioComponent):
                output_components.append(await self._radio_component(component))
            elif isinstance(component, FormIoSelectComponent):
                output_components.append(await self._select_component(component))
            elif isinstance(component, FormIoDateComponent):
                output_components.append(await self._date_component(component))
            elif isinstance(component, FormIoTimeComponent):
                output_components.append(await self._time_component(component))

        return output_components

    async def _panel_component(self, component: FormIoPanelComponent) -> FormPanelComponentOutput:
        children = await component.awaitable_attrs.components
        children_output = await self.__call__(children)

        return FormPanelComponentOutput(
            title=await component.awaitable_attrs.title,
            label=component.label,
            description=component.description,
            key=component.key,
            type=component.type,
            input=component.input,
            position=component.position,
            components=children_output,
        )


class FormOutputFactory:
    _components: FormComponentOutputFactory

    def __init__(self, components_factory: FormComponentOutputFactory):
        self._components = components_factory

    async def __call__(self, form: Form) -> FormOutput:
        components = await form.awaitable_attrs.components
        classification = await form.awaitable_attrs.classification

        return FormOutput(
            id=form.id,
            title=form.title,
            display=form.display,
            classification=classification.id if classification else None,
            components=await self._components(components),
            created_at=form.created_at,
            updated_at=form.updated_at,
        )


class AssetTypeOutputFactory:
    def __call__(self, asset_type: AssetType) -> AssetTypeOutput:
        return AssetTypeOutput(
            id=asset_type.id,
            name=asset_type.name,
            class_name=asset_type.class_name,
            max_assets=asset_type.max_assets,
            arguments=asset_type.arguments,
            created_at=asset_type.created_at,
            updated_at=asset_type.updated_at,
        )


class SimpleClassificationOutputFactory:
    _asset_type: AssetTypeOutputFactory

    def __init__(self, asset_type: AssetTypeOutputFactory):
        self._output_asset_type = asset_type

    async def __call__(self, classification: Classification | None) -> SimpleClassificationOutput | None:
        if classification is None:
            return None

        asset_type = await classification.awaitable_attrs.asset_type

        return SimpleClassificationOutput(
            id=classification.id,
            name=classification.name,
            instructions=classification.instructions,
            asset_type=self._output_asset_type(asset_type) if asset_type else None,
            created_at=classification.created_at,
            updated_at=classification.updated_at,
        )


class LabelOutputFactory:
    def __call__(self, label: Label) -> LabelOutput:
        return LabelOutput(
            id=label.id,
            name=label.name,
            created_at=label.created_at,
            updated_at=label.updated_at,
        )


class SourceOutputFactory:
    def __call__(self, source: Source) -> SourceOutput:
        return SourceOutput(
            id=source.id,
            name=source.name,
            created_at=source.created_at,
            updated_at=source.updated_at,
        )


class NoteOutputFactory:
    """Requires: note.user to be loaded."""

    def __call__(self, note: Note) -> NoteOutput:

        return NoteOutput(
            id=note.id,
            text=note.text,
            melding_id=note.melding_id,
            user=UserOutput(
                id=note.user.id,
                email=note.user.email,
                username=note.user.username,
                created_at=note.user.created_at,
                updated_at=note.user.updated_at,
            ),
            classification_id=note.classification_id,
            parent_note_id=note.parent_note_id,
            parent_note_text_snapshot=note.parent_note_text_snapshot,
            parent_updated_at_snapshot=note.parent_updated_at_snapshot,
            created_at=note.created_at,
            updated_at=note.updated_at,
        )


class NoteListOutputFactory:
    _output_note: NoteOutputFactory

    def __init__(self, note_output_factory: NoteOutputFactory):
        self._output_note = note_output_factory

    def __call__(self, notes: Sequence[Note]) -> list[NoteOutput]:
        return [self._output_note(note) for note in notes]


class MeldingOutputFactory:
    _transform_location: LocationOutputTransformer
    _output_classification: SimpleClassificationOutputFactory
    _output_label: LabelOutputFactory
    _output_source: SourceOutputFactory

    def __init__(
        self,
        location_transformer: LocationOutputTransformer,
        classification: SimpleClassificationOutputFactory,
        label: LabelOutputFactory,
        source: SourceOutputFactory,
    ):
        self._transform_location = location_transformer
        self._output_classification = classification
        self._output_label = label
        self._output_source = source

    async def __call__(self, melding: Melding) -> MeldingOutput:
        if melding.geo_location is None:
            geojson = None
        else:
            geojson = self._transform_location(melding.geo_location)

        classification = await melding.awaitable_attrs.classification
        labels = await melding.awaitable_attrs.labels
        source = await melding.awaitable_attrs.source

        service_level_objective = (
            MeldingServiceLevelObjectiveOutput(
                days=melding.service_level_objective.days,
                day_type=melding.service_level_objective.day_type,
                date_start=melding.service_level_objective.date_start,
                days_passed=melding.service_level_objective.days_passed,
            )
            if melding.service_level_objective
            else None
        )

        return MeldingOutput(
            id=melding.id,
            public_id=melding.public_id,
            text=melding.text,
            state=melding.state,
            urgency=melding.urgency,
            classification=await self._output_classification(classification),
            service_level_objective=service_level_objective,
            created_at=melding.created_at,
            updated_at=melding.updated_at,
            geo_location=geojson,
            street=melding.street,
            house_number=melding.house_number,
            house_number_addition=melding.house_number_addition,
            postal_code=melding.postal_code,
            city=melding.city,
            email=melding.email,
            phone=melding.phone,
            labels=[self._output_label(label) for label in labels],
            source=self._output_source(source) if source is not None else None,
        )


class MeldingCreateOutputFactory:
    _classification: SimpleClassificationOutputFactory

    def __init__(self, classification: SimpleClassificationOutputFactory):
        self._output_classification = classification

    async def __call__(self, melding: Melding) -> MeldingCreateOutput:
        classification = await melding.awaitable_attrs.classification

        service_level_objective = (
            MeldingServiceLevelObjectiveOutput(
                days=melding.service_level_objective.days,
                day_type=melding.service_level_objective.day_type,
                date_start=melding.service_level_objective.date_start,
                days_passed=melding.service_level_objective.days_passed,
            )
            if melding.service_level_objective
            else None
        )

        return MeldingCreateOutput(
            id=melding.id,
            public_id=melding.public_id,
            text=melding.text,
            state=melding.state,
            urgency=melding.urgency,
            classification=await self._output_classification(classification),
            service_level_objective=service_level_objective,
            token=melding.token,
            created_at=melding.created_at,
            updated_at=melding.updated_at,
        )


class MeldingUpdateOutputFactory(MeldingOutputFactory):
    _transform_location: LocationOutputTransformer
    _output_classification: SimpleClassificationOutputFactory
    _output_label: LabelOutputFactory
    _output_source: SourceOutputFactory

    def __init__(
        self,
        location_transformer: LocationOutputTransformer,
        classification: SimpleClassificationOutputFactory,
        label_output_factory: LabelOutputFactory,
        source_output_factory: SourceOutputFactory,
    ):
        self._transform_location = location_transformer
        self._output_classification = classification
        self._output_label = label_output_factory
        self._output_source = source_output_factory

    async def __call__(self, melding: Melding) -> MeldingUpdateOutput:
        if melding.geo_location is None:
            geojson = None
        else:
            geojson = self._transform_location(melding.geo_location)

        classification = await melding.awaitable_attrs.classification
        labels = await melding.awaitable_attrs.labels
        source = await melding.awaitable_attrs.source

        return MeldingUpdateOutput(
            id=melding.id,
            public_id=melding.public_id,
            text=melding.text,
            state=melding.state,
            urgency=melding.urgency,
            classification=await self._output_classification(classification),
            created_at=melding.created_at,
            updated_at=melding.updated_at,
            geo_location=geojson,
            street=melding.street,
            house_number=melding.house_number,
            house_number_addition=melding.house_number_addition,
            postal_code=melding.postal_code,
            city=melding.city,
            email=melding.email,
            phone=melding.phone,
            token=melding.token,
            labels=[self._output_label(label) for label in labels],
            source=self._output_source(source) if source is not None else None,
        )


class UnsupportedAnswerTypeException(Exception):
    def __init__(self, answer_type: type):
        super().__init__(f"Unsupported answer-question output type: {answer_type}")


class AnswerOutputFactory:
    async def __call__(self, answer: Answer) -> AnswerOutputUnion:
        fields = {
            "id": answer.id,
            "type": answer.type,
            "created_at": answer.created_at,
            "updated_at": answer.updated_at,
            "original_question_text": answer.original_question_text,
            "component_position": answer.component_position,
            "panel_position": answer.panel_position,
        }

        # Subclass attributes are not eagerly loaded by default
        if isinstance(answer, TextAnswer):
            return TextAnswerOutput(
                **fields,
                text=await answer.awaitable_attrs.text,
            )
        elif isinstance(answer, TimeAnswer):
            return TimeAnswerOutput(
                **fields,
                time=await answer.awaitable_attrs.time,
            )
        elif isinstance(answer, DateAnswer):
            return DateAnswerOutput(
                **fields,
                date=await answer.awaitable_attrs.date,
            )
        elif isinstance(answer, ValueLabelAnswer):
            return ValueLabelAnswerOutput(
                **fields,
                values_and_labels=await answer.awaitable_attrs.values_and_labels,
            )
        else:
            raise UnsupportedAnswerTypeException(type(answer))


class AnswerQuestionOutputFactory:
    """Output a combination of answer and question models"""

    async def __call__(self, answer: Answer, question: QuestionOutput) -> AnswerQuestionOutputUnion:
        fields = {
            "id": answer.id,
            "type": answer.type,
            "created_at": answer.created_at,
            "updated_at": answer.updated_at,
            "question": question,
            "original_question_text": answer.original_question_text,
            "component_position": answer.component_position,
            "panel_position": answer.panel_position,
        }

        # Subclass attributes are not eagerly loaded by default
        if isinstance(answer, TextAnswer):
            return TextAnswerQuestionOutput(
                **fields,
                text=await answer.awaitable_attrs.text,
            )
        elif isinstance(answer, TimeAnswer):
            return TimeAnswerQuestionOutput(
                **fields,
                time=await answer.awaitable_attrs.time,
            )
        elif isinstance(answer, DateAnswer):
            return DateAnswerQuestionOutput(
                **fields,
                date=await answer.awaitable_attrs.date,
            )
        elif isinstance(answer, ValueLabelAnswer):
            return ValueLabelAnswerQuestionOutput(
                **fields,
                values_and_labels=await answer.awaitable_attrs.values_and_labels,
            )
        else:
            raise UnsupportedAnswerTypeException(type(answer))


class AnswerListOutputFactory:
    _output_answer: AnswerQuestionOutputFactory

    def __init__(self, answer_output_factory: AnswerQuestionOutputFactory):
        self._output_answer = answer_output_factory

    async def __call__(self, answers: Sequence[Answer]) -> list[AnswerQuestionOutputUnion]:
        flattened: dict[int, AnswerQuestionOutputUnion] = {}

        highest_panel_position = 0
        highest_component_position = 0

        for answer in answers:
            question = answer.question

            component = question.component
            panel = component.parent if component else None

            question_output = QuestionOutput(
                id=question.id,
                text=question.text,
                created_at=question.created_at,
                updated_at=question.updated_at,
            )
            output = await self._output_answer(answer, question_output)

            # Use this fallback to deal with panels or components which have been deleted
            if panel and panel.position is not None:
                panel_position = panel.position
            else:
                panel_position = highest_panel_position + 1

            if component and component.position is not None:
                component_position = component.position
            else:
                component_position = highest_component_position + 1

            highest_panel_position = max(highest_panel_position, panel_position)
            highest_component_position = max(highest_component_position, component_position)

            flattened[int(f"{panel_position}00000{component_position}")] = output

        _sorted = dict(sorted(flattened.items()))

        return [*_sorted.values()]


class StatesOutputFactory:
    def __call__(self, states: list[str]) -> StatesOutput:
        return StatesOutput(states=states)


class SimpleFormOutputFactory:
    def __call__(self, form: Form) -> SimpleFormOutput:
        return SimpleFormOutput(
            id=form.id,
            title=form.title,
            display=form.display,
            classification=form.classification_id,
            created_at=form.created_at,
            updated_at=form.updated_at,
        )


class AssetOutputFactory:
    def __call__(self, asset: Asset) -> AssetOutput:
        return AssetOutput(
            id=asset.id,
            external_id=asset.external_id,
            label=asset.label,
            subtype=asset.subtype,
            created_at=asset.created_at,
            updated_at=asset.updated_at,
        )


class AttachmentOutputFactory:
    def __call__(self, attachment: Attachment) -> AttachmentOutput:

        if attachment.has_thumbnail:
            thumbnail = ThumbnailObject(
                filename=attachment.thumbnail_file_name,
                media_type=attachment.thumbnail_media_type,
            )
        else:
            thumbnail = None

        if attachment.has_optimized:
            optimized = OptimizedMediaObject(
                filename=attachment.optimized_file_name,
                media_type=attachment.optimized_media_type,
            )
        else:
            optimized = None

        return AttachmentOutput(
            id=attachment.id,
            original_filename=attachment.original_filename,
            original_media_type=attachment.original_media_type,
            is_image=attachment.is_image,
            thumbnail=thumbnail,
            optimized=optimized,
            created_at=attachment.created_at,
            updated_at=attachment.updated_at,
            user=(
                UserOutput(
                    id=attachment.user.id,
                    email=attachment.user.email,
                    username=attachment.user.username,
                    created_at=attachment.user.created_at,
                    updated_at=attachment.user.updated_at,
                )
                if attachment.user is not None
                else None
            ),
        )
