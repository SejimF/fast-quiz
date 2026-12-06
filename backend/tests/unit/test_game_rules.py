from fractions import Fraction
from uuid import UUID, uuid4

import pytest

from app.modules.game.checker import check_answer
from app.modules.game.schemas import AnswerInput, QuestionSnapshot, SnapshotOption
from app.modules.game.scoring import Standing, rank_players, score_answer
from app.modules.questions.schemas import QuestionType, TextCheck


@pytest.mark.parametrize(
    ("elapsed", "ratio", "expected"),
    [
        (0, Fraction(1), 1000),
        (4000, Fraction(1), 900),
        (20000, Fraction(1), 500),
        (20300, Fraction(1), 500),
        (4000, Fraction(1, 3), 300),
        (19980, Fraction(1), 501),
    ],
)
def test_score_boundaries(elapsed: int, ratio: Fraction, expected: int) -> None:
    assert score_answer(1000, 20000, elapsed, ratio) == expected


def test_rank_uses_total_correct_time() -> None:
    entries = [
        Standing(UUID(int=1), 100, 2000),
        Standing(UUID(int=2), 100, 1000),
        Standing(UUID(int=3), 110, 3000),
    ]
    assert rank_players(entries) == [entries[2], entries[1], entries[0]]


def snapshot(type_: QuestionType) -> QuestionSnapshot:
    return QuestionSnapshot(
        id=uuid4(),
        type=type_,
        text="Question",
        options=[],
        text_answers=[],
        text_check=TextCheck(),
        explanation=None,
        time_limit_sec=20,
        points=1000,
    )


def test_option_credit() -> None:
    question = snapshot(QuestionType.MULTIPLE)
    question.options = [
        SnapshotOption(id=uuid4(), text=str(index), is_correct=index < 3) for index in range(5)
    ]
    ids = [option.id for option in question.options]
    assert check_answer(question, AnswerInput(option_ids=ids[:2])) == Fraction(2, 3)
    assert check_answer(question, AnswerInput(option_ids=[*ids[:2], ids[3]])) == Fraction(1, 3)
    assert check_answer(question, AnswerInput(option_ids=ids[2:])) == 0
    question.type = QuestionType.SINGLE
    question.options = question.options[2:]
    assert check_answer(question, AnswerInput(option_ids=[ids[2]])) == 1
    assert check_answer(question, AnswerInput(option_ids=[ids[3]])) == 0


def test_text_normalization_and_fuzzy_distance() -> None:
    question = snapshot(QuestionType.TEXT)
    question.text_answers = ["Ёлочка", "Рим"]
    question.text_check = TextCheck(fuzzy_distance=1)
    assert check_answer(question, AnswerInput(text=" «елочка» ")) == 1
    assert check_answer(question, AnswerInput(text="елачка")) == 1
    assert check_answer(question, AnswerInput(text="Рым")) == 0
    question.text_check = TextCheck(case_sensitive=True)
    assert check_answer(question, AnswerInput(text="ёлочка")) == 0
    assert check_answer(question, AnswerInput(text="Елочка")) == 1
