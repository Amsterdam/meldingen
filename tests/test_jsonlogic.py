import pytest
from jsonlogic import JSONLogicSyntaxError
from jsonlogic.registry import UnknownOperator
from jsonlogic.resolving import DotReferenceParser

from meldingen.jsonlogic import JSONLogicValidationException, JSONLogicValidator


@pytest.fixture
def jsonlogic_validator() -> JSONLogicValidator:
    return JSONLogicValidator(DotReferenceParser())


def test_validation_fails_when_jsonlogic_evaluation_fails(jsonlogic_validator: JSONLogicValidator) -> None:
    with pytest.raises(JSONLogicValidationException) as exception_info:
        jsonlogic_validator('{">=":[1, 10]}', {})

    assert exception_info.value.msg == "Input is not valid"
    assert exception_info.value.input == {}


def test_validation_succeeds_for_if_statement(jsonlogic_validator: JSONLogicValidator) -> None:
    logic = '{"if": [{"==": [{"var": ["text"]},"Water"]}, true, "You must type \'Water\'!"]}'
    jsonlogic_validator(logic, {"text": "Water"})


@pytest.mark.parametrize(
    "logic, error_msg, data",
    [
        (
            '{"if": [{"==": [{"var": ["text"]},"Water"]}, true, "You must type \'Water\'!"]}',
            "You must type 'Water'!",
            {"text": "Fire"},
        ),
        (
            '{"if": [{"!=": [{"var": "text"},"Fire"]}, true, "You must not type \'Fire\'!"]}',
            "You must not type 'Fire'!",
            {"text": "Fire"},
        ),
    ],
)
def test_validation_fails_with_custom_message_for_if_statement(
    jsonlogic_validator: JSONLogicValidator, logic: str, error_msg: str, data: dict[str, str]
) -> None:
    with pytest.raises(JSONLogicValidationException) as exception_info:
        jsonlogic_validator(logic, data)

    assert exception_info.value.msg == error_msg
    assert exception_info.value.input == data


@pytest.mark.parametrize(
    "logic, error_msg, data",
    [
        (
            '{"if": [{"non_existing_operator": [{"var": ["text"]},"Water"]}, true, "You must type \'Water\'!"]}',
            "You must type 'Water'!",
            {"text": "Fire"},
        ),
    ],
)
def test_validation_fails_with_non_existing_operator(
    jsonlogic_validator: JSONLogicValidator, logic: str, error_msg: str, data: dict[str, str]
) -> None:
    with pytest.raises(UnknownOperator):
        jsonlogic_validator(logic, data)


def test_jsonlogic_validation_succeeds(jsonlogic_validator: JSONLogicValidator) -> None:
    jsonlogic_validator('{">=":[10, 10]}', {})


def test_jsonlogic_validation_succeeds_when_using_data(jsonlogic_validator: JSONLogicValidator) -> None:
    jsonlogic_validator('{"==": [{"var": ["text"]}, "This is test data"]}', {"text": "This is test data"})


@pytest.mark.parametrize(
    "logic, error_msg, data",
    [
        (
            '{"if": [{"<":[{"length": {"var": ["text"]}},3]},true,"Too long"]}',
            "Too long",
            {"text": "Longerthan3"},
        ),
        (
            '{"if": [{"<":[{"length": {"var": ["text"]}},3]},true,"Too long"]}',
            "Too long",
            {"text": "abc"},
        ),
        (
            '{"if": [{"<=":[{"length": {"var": ["text"]}},5]},true,"Too long, too bad"]}',
            "Too long, too bad",
            {"text": "123456"},
        ),
    ],
)
def test_length_operator_negative(
    jsonlogic_validator: JSONLogicValidator, logic: str, error_msg: str | bool, data: dict[str, str]
) -> None:
    with pytest.raises(JSONLogicValidationException) as exception_info:
        jsonlogic_validator(logic, data)

    assert exception_info.value.msg == error_msg


def test_length_operator_positive(jsonlogic_validator: JSONLogicValidator) -> None:
    jsonlogic_validator('{"if": [{"<=":[{"length": {"var": ["text"]}},3]},true,"Too long"]}', {"text": "ABC"})


@pytest.mark.parametrize(
    "logic,argument_count",
    [('{"length": []}', 0), ('{"length": ["ABC", "DEF"]}', 2)],
)
def test_length_operator_invalid_argument_count(
    jsonlogic_validator: JSONLogicValidator, logic: str, argument_count: int
) -> None:
    with pytest.raises(JSONLogicSyntaxError, match=f"^Expected 1 argument, got {argument_count}$"):
        jsonlogic_validator(logic, {})


def test_comparison_operator_too_many_arguments(jsonlogic_validator: JSONLogicValidator) -> None:
    with pytest.raises(JSONLogicSyntaxError):
        jsonlogic_validator('{"if": [{"<=":[{"length": {"var": ["text"]}},3,5]},true,"Too long"]}', {"text": "ABC"})


def test_two_length_operators(jsonlogic_validator: JSONLogicValidator) -> None:
    logic = """
    {
        "if": [
            { ">=": [ { "length": { "var": ["text"] } }, 2 ] },
            { "if": [
                { "<=": [ { "length": { "var": ["text"] } }, 3 ] },
                true,
                "Too long"
            ] },
            "Too short"
        ]
    }
    """
    # Passes both (length 2 or 3)
    jsonlogic_validator(logic, {"text": "AB"})
    jsonlogic_validator(logic, {"text": "ABC"})

    # Fails min
    with pytest.raises(JSONLogicValidationException) as exc_min:
        jsonlogic_validator(logic, {"text": "A"})
    assert exc_min.value.msg == "Too short"

    # Fails max
    with pytest.raises(JSONLogicValidationException) as exc_max:
        jsonlogic_validator(logic, {"text": "ABCD"})
    assert exc_max.value.msg == "Too long"
