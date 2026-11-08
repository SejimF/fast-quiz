import pytest

from app.core.text import slugify


@pytest.mark.parametrize(
    ("raw", "slug"),
    [
        ("Базы данных", "базы данных"),
        ("  Базы  данных ", "базы данных"),
        ("БАЗЫ\tДАННЫХ", "базы данных"),
        ("Ёлки", "елки"),
        ("ёжик и ЁЖ", "ежик и еж"),
        ("SQL", "sql"),
        ("a \n b", "a b"),
    ],
)
def test_slugify(raw: str, slug: str) -> None:
    assert slugify(raw) == slug


def test_variants_of_one_name_share_a_slug() -> None:
    assert slugify("  Базы  данных ") == slugify("базы данных")


@pytest.mark.parametrize("raw", ["", "   ", "\t\n"])
def test_blank_name_rejected(raw: str) -> None:
    with pytest.raises(ValueError):
        slugify(raw)
