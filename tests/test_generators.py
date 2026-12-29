import pytest

from meldingen.generators import PublicIdGenerator


def test_public_id_generator() -> None:
    generator = PublicIdGenerator("a")

    alphabet = generator()

    assert generator._alphabet == "a"

    assert len(alphabet) == 6
    assert alphabet == "aaaaaa"


def test_public_id_generator_no_arguments() -> None:
    generator = PublicIdGenerator()

    alphabet = generator()

    assert generator._alphabet == "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

    assert len(alphabet) == 6
    assert set(alphabet) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")


@pytest.mark.parametrize("length", [0, 1, 12])
def test_public_id_generator_custom_length(length: int) -> None:
    generator = PublicIdGenerator("a")

    public_id = generator(length=length)

    assert public_id == "a" * length
