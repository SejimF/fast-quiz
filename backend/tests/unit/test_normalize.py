import pytest

from app.core.text import normalize


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Москва", "москва"),
        ("  Москва  ", "москва"),
        ("г.  Москва", "г. москва"),  # inner punctuation and spacing kept, spaces collapsed
        ("«Москва!»", "москва"),  # punctuation stripped at the edges
        ("...Москва?!", "москва"),
        ("(SQL)", "sql"),
        ("Ёжик", "ежик"),
        ("ﬁle", "file"),  # NFKC: ligature
        ("ＳＱＬ", "sql"),  # NFKC: full-width letters
        ("H₂O", "h2o"),  # NFKC: subscript digit
        ("C++", "c++"),  # symbols are not punctuation
        ("C#", "c#"),  # meaningful marks are kept at the edges (decisions.md)
        ("100%", "100%"),
        ("AT&T", "at&t"),
        ("@home", "@home"),
        ("C*", "c*"),
        ("-42", "42"),
        ("\tдва\nслова ", "два слова"),
    ],
)
def test_normalize(raw: str, expected: str) -> None:
    assert normalize(raw) == expected


def test_case_sensitive_keeps_case_but_applies_the_rest() -> None:
    assert normalize("  «Ёлка  Москва» ", case_sensitive=True) == "Елка Москва"


@pytest.mark.parametrize("raw", ["", "   ", "!!!", "«»"])
def test_only_punctuation_or_spaces_gives_empty_string(raw: str) -> None:
    assert normalize(raw) == ""


def test_normalize_is_idempotent() -> None:
    once = normalize("  «Г.  Москва!» ")
    assert normalize(once) == once
