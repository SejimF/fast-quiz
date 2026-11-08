"""Pure text helpers shared by catalog (slugs) and the game checker (answer normalization)."""

import unicodedata


def _collapse_spaces(text: str) -> str:
    return " ".join(text.split())


def _fold_yo(text: str) -> str:
    return text.replace("ё", "е").replace("Ё", "Е")


def slugify(name: str) -> str:
    """Category slug: lower, trim, collapsed whitespace, ё→е (docs/SPEC.md, section 3)."""
    slug = _collapse_spaces(_fold_yo(name.lower()))
    if not slug:
        raise ValueError("name is blank")
    return slug


# Unicode classifies these as punctuation, but in answers they carry meaning
# ("C#", "100%", "AT&T", "@home"), so they are kept at the edges (decisions.md).
_MEANINGFUL_MARKS = frozenset("#%&@*")


def _is_edge_trimmable(char: str) -> bool:
    if char.isspace():
        return True
    return unicodedata.category(char).startswith("P") and char not in _MEANINGFUL_MARKS


def _strip_edges(text: str) -> str:
    start, end = 0, len(text)
    while start < end and _is_edge_trimmable(text[start]):
        start += 1
    while end > start and _is_edge_trimmable(text[end - 1]):
        end -= 1
    return text[start:end]


def normalize(text: str, *, case_sensitive: bool = False) -> str:
    """Text answer normalization (docs/SPEC.md, section 4, "Проверка текстовых ответов")."""
    result = unicodedata.normalize("NFKC", text)
    if not case_sensitive:
        result = result.lower()
    return _collapse_spaces(_strip_edges(_fold_yo(result)))
