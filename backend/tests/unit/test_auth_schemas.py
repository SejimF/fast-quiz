from typing import Any

import pytest
from pydantic import ValidationError

from app.modules.auth.schemas import RegisterRequest

VALID: dict[str, Any] = {
    "email": "alice@example.com",
    "username": "alice_01",
    "password": "s3cret-pass",
    "display_name": "Alice",
}


def _errors_for(**override: Any) -> set[str]:
    with pytest.raises(ValidationError) as exc_info:
        RegisterRequest(**{**VALID, **override})
    return {str(err["loc"][0]) for err in exc_info.value.errors()}


def test_valid_payload_accepted() -> None:
    request = RegisterRequest(**VALID)

    assert request.username == "alice_01"


@pytest.mark.parametrize("username", ["abc", "a" * 32, "user_123", "___"])
def test_username_boundaries_accepted(username: str) -> None:
    assert RegisterRequest(**{**VALID, "username": username}).username == username


@pytest.mark.parametrize(
    "username", ["ab", "a" * 33, "with-dash", "with space", "юзер", "dot.ted", "Ab", ""]
)
def test_invalid_username_rejected(username: str) -> None:
    assert _errors_for(username=username) == {"username"}


@pytest.mark.parametrize(("raw", "normalized"), [("Alice", "alice"), ("BOB_42", "bob_42")])
def test_username_is_lowercased_before_validation(raw: str, normalized: str) -> None:
    assert RegisterRequest(**{**VALID, "username": raw}).username == normalized


def test_password_of_8_chars_accepted() -> None:
    assert RegisterRequest(**{**VALID, "password": "12345678"}).password == "12345678"


def test_short_password_rejected() -> None:
    assert _errors_for(password="1234567") == {"password"}


@pytest.mark.parametrize("email", ["not-an-email", "a@", "@b.com", ""])
def test_invalid_email_rejected(email: str) -> None:
    assert _errors_for(email=email) == {"email"}


def test_display_name_is_trimmed() -> None:
    assert RegisterRequest(**{**VALID, "display_name": "  Alice  "}).display_name == "Alice"


@pytest.mark.parametrize("display_name", ["", "   ", "x" * 65])
def test_invalid_display_name_rejected(display_name: str) -> None:
    assert _errors_for(display_name=display_name) == {"display_name"}


def test_display_name_of_64_chars_accepted() -> None:
    assert RegisterRequest(**{**VALID, "display_name": "x" * 64}).display_name == "x" * 64
