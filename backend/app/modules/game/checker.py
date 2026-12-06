from fractions import Fraction

from app.core.errors import validation_error
from app.core.text import normalize
from app.modules.game.schemas import AnswerInput, QuestionSnapshot
from app.modules.questions.schemas import QuestionType


def levenshtein(left: str, right: str, limit: int) -> int:
    if abs(len(left) - len(right)) > limit:
        return limit + 1
    previous = list(range(len(right) + 1))
    for index, char in enumerate(left, start=1):
        row = [index]
        for offset, other in enumerate(right, start=1):
            row.append(
                min(row[-1] + 1, previous[offset] + 1, previous[offset - 1] + (char != other))
            )
        if min(row) > limit:
            return limit + 1
        previous = row
    return previous[-1]


def check_answer(question: QuestionSnapshot, answer: AnswerInput) -> Fraction:
    if question.type == QuestionType.TEXT:
        if answer.text is None or answer.option_ids is not None:
            raise validation_error({"text": "Supply a text answer"})
        case_sensitive = question.text_check.case_sensitive
        value = normalize(answer.text, case_sensitive=case_sensitive)
        if not value:
            raise validation_error({"text": "Supply a non-empty answer"})
        limit = question.text_check.fuzzy_distance
        for candidate in question.text_answers:
            target = normalize(candidate, case_sensitive=case_sensitive)
            if value == target or (
                limit
                and min(len(value), len(target)) >= 5
                and levenshtein(value, target, limit) <= limit
            ):
                return Fraction(1)
        return Fraction(0)

    selected = set(answer.option_ids or ())
    options = {option.id for option in question.options}
    if not selected or answer.text is not None or not selected <= options:
        raise validation_error({"option_ids": "Select options from this question"})
    if question.type == QuestionType.SINGLE and len(selected) != 1:
        raise validation_error({"option_ids": "Select one option"})
    correct = {option.id for option in question.options if option.is_correct}
    return Fraction(max(0, len(selected & correct) - len(selected - correct)), len(correct))
