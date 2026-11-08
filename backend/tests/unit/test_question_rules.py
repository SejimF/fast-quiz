from typing import Any

import pytest
from pydantic import ValidationError

from app.modules.questions.rules import check_integrity
from app.modules.questions.schemas import OptionIn, QuestionCreate, QuestionType


def opts(*correct: bool) -> list[OptionIn]:
    return [OptionIn(text=f"option {i}", is_correct=c) for i, c in enumerate(correct)]


# --- integrity rules (docs/SPEC.md, section 3) ---


@pytest.mark.parametrize(
    ("qtype", "options", "answers"),
    [
        (QuestionType.SINGLE, opts(True, False), []),
        (QuestionType.SINGLE, opts(False, True, False, False), []),
        (QuestionType.MULTIPLE, opts(True, False), []),
        (QuestionType.MULTIPLE, opts(True, True, True), []),
        (QuestionType.TEXT, [], ["Москва"]),
    ],
)
def test_valid_questions_pass(
    qtype: QuestionType, options: list[OptionIn], answers: list[str]
) -> None:
    assert check_integrity(qtype, options, answers) == {}


@pytest.mark.parametrize(
    ("qtype", "options", "answers", "field"),
    [
        (QuestionType.SINGLE, opts(True, True), [], "options"),  # two correct
        (QuestionType.SINGLE, opts(False, False), [], "options"),  # none correct
        (QuestionType.SINGLE, opts(True), [], "options"),  # fewer than two
        (QuestionType.SINGLE, [], [], "options"),
        (QuestionType.MULTIPLE, opts(True), [], "options"),
        (QuestionType.MULTIPLE, opts(False, False), [], "options"),  # none correct
        (QuestionType.TEXT, [], [], "text_answers"),
        (QuestionType.TEXT, opts(True, False), ["Москва"], "options"),  # text has no options
        (QuestionType.SINGLE, opts(True, False), ["Москва"], "text_answers"),
        (QuestionType.MULTIPLE, opts(True, False), ["x"], "text_answers"),
    ],
)
def test_invalid_questions_report_the_field(
    qtype: QuestionType, options: list[OptionIn], answers: list[str], field: str
) -> None:
    errors = check_integrity(qtype, options, answers)

    assert set(errors) == {field}
    assert errors[field]


def test_text_answer_that_normalizes_to_empty_is_rejected() -> None:
    assert set(check_integrity(QuestionType.TEXT, [], ["!!!"])) == {"text_answers"}


# --- field constraints of the input schema ---

VALID: dict[str, Any] = {
    "type": "single",
    "text": "Столица России?",
    "options": [{"text": "Москва", "is_correct": True}, {"text": "Казань"}],
}


def _error_fields(**override: Any) -> set[str]:
    with pytest.raises(ValidationError) as exc_info:
        QuestionCreate(**{**VALID, **override})
    return {str(err["loc"][0]) for err in exc_info.value.errors()}


def test_defaults() -> None:
    question = QuestionCreate(**VALID)

    assert question.points == 1000
    assert question.time_limit_sec is None
    assert question.tags == []
    assert question.category is None
    assert question.text_check.case_sensitive is False
    assert question.text_check.fuzzy_distance == 0


def test_text_of_2000_chars_accepted_and_2001_rejected() -> None:
    assert QuestionCreate(**{**VALID, "text": "x" * 2000}).text == "x" * 2000
    assert _error_fields(text="x" * 2001) == {"text"}


@pytest.mark.parametrize("text", ["", "   "])
def test_blank_text_rejected(text: str) -> None:
    assert _error_fields(text=text) == {"text"}


def test_tags_are_trimmed_lowercased_and_deduplicated() -> None:
    question = QuestionCreate(**{**VALID, "tags": [" SQL ", "sql", "Backend", "x" * 32]})

    assert question.tags == ["sql", "backend", "x" * 32]


@pytest.mark.parametrize("tag", ["", "  ", "x" * 33])
def test_invalid_tag_rejected(tag: str) -> None:
    assert _error_fields(tags=[tag]) == {"tags"}


@pytest.mark.parametrize("value", [4, 301, 0])
def test_time_limit_out_of_range_rejected(value: int) -> None:
    assert _error_fields(time_limit_sec=value) == {"time_limit_sec"}


@pytest.mark.parametrize("value", [5, 300])
def test_time_limit_boundaries_accepted(value: int) -> None:
    assert QuestionCreate(**{**VALID, "time_limit_sec": value}).time_limit_sec == value


@pytest.mark.parametrize("value", [0, -1])
def test_non_positive_points_rejected(value: int) -> None:
    assert _error_fields(points=value) == {"points"}


def test_limits_on_options_and_answers() -> None:
    eleven = [{"text": f"o{i}"} for i in range(11)]
    assert _error_fields(options=eleven) == {"options"}
    assert _error_fields(options=[{"text": "x" * 501}, {"text": "b"}]) == {"options"}
    assert _error_fields(type="text", options=[], text_answers=["a"] * 21) == {"text_answers"}
    assert _error_fields(type="text", options=[], text_answers=["x" * 201]) == {"text_answers"}
    assert _error_fields(explanation="x" * 2001) == {"explanation"}


@pytest.mark.parametrize("distance", [-1, 3])
def test_fuzzy_distance_out_of_range_rejected(distance: int) -> None:
    assert _error_fields(text_check={"fuzzy_distance": distance}) == {"text_check"}


def test_category_needs_id_or_name() -> None:
    assert _error_fields(category={"id": None, "name": None}) == {"category"}
    assert _error_fields(category={"name": "   "}) == {"category"}
