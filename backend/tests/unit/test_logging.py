import json

import pytest
import structlog

from app.core.logging import configure_logging


def test_logs_are_json_with_event_level_and_context(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")

    structlog.get_logger("test").info("room.started", room_id=7)

    record = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert record["event"] == "room.started"
    assert record["level"] == "info"
    assert record["room_id"] == 7
    assert "timestamp" in record


def test_bound_context_vars_are_included(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")
    structlog.contextvars.bind_contextvars(request_id="abc")
    try:
        structlog.get_logger("test").info("request.done")
    finally:
        structlog.contextvars.clear_contextvars()

    record = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert record["request_id"] == "abc"


def test_messages_below_level_are_dropped(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("WARNING")

    structlog.get_logger("test").info("hidden")

    assert capsys.readouterr().out == ""
