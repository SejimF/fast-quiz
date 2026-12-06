from importlib.util import find_spec

import pytest

from app.core.errors import AppError


@pytest.mark.parametrize(
    ("current", "target", "allowed"),
    [
        ("lobby", "countdown", True),
        ("lobby", "cancelled", True),
        ("lobby", "finished", False),
        ("countdown", "in_progress", True),
        ("countdown", "cancelled", True),
        ("countdown", "lobby", False),
        ("in_progress", "finished", True),
        ("in_progress", "cancelled", True),
        ("finished", "cancelled", False),
        ("cancelled", "lobby", False),
    ],
)
def test_room_status_transition(current: str, target: str, allowed: bool) -> None:
    assert find_spec("app.modules.rooms") is not None, "Room status transitions are missing"
    from app.modules.rooms.status import RoomStatus, require_transition

    before, after = RoomStatus(current), RoomStatus(target)
    if allowed:
        require_transition(before, after)
    else:
        with pytest.raises(AppError) as error:
            require_transition(before, after)
        assert error.value.status_code == 409
