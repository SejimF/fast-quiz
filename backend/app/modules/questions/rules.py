"""Question integrity rules (docs/SPEC.md, section 3). Pure: no I/O, used by the service."""

from collections.abc import Sequence

from app.core.text import normalize
from app.modules.questions.schemas import OptionIn, QuestionType

MIN_OPTIONS = 2


def _check_choice(qtype: QuestionType, options: Sequence[OptionIn]) -> str | None:
    if len(options) < MIN_OPTIONS:
        return f"At least {MIN_OPTIONS} options are required"
    correct = sum(option.is_correct for option in options)
    if qtype is QuestionType.SINGLE and correct != 1:
        return "Exactly one option must be correct"
    if qtype is QuestionType.MULTIPLE and correct < 1:
        return "At least one option must be correct"
    return None


def check_integrity(
    qtype: QuestionType, options: Sequence[OptionIn], text_answers: Sequence[str]
) -> dict[str, str]:
    """Return field -> message for every violated rule; empty dict means the question is valid."""
    errors: dict[str, str] = {}
    if qtype is QuestionType.TEXT:
        if options:
            errors["options"] = "Text questions have no options"
        if not any(normalize(answer) for answer in text_answers):
            errors["text_answers"] = "At least one accepted answer is required"
        return errors

    if text_answers:
        errors["text_answers"] = "Only text questions have accepted answers"
    if (message := _check_choice(qtype, options)) is not None:
        errors["options"] = message
    return errors
