from typing import Any


class QueryCounter:
    """Counts SQL statements; attached to the test engine by the `queries` fixture."""

    def __init__(self) -> None:
        self.count = 0

    def __call__(self, *_: Any) -> None:
        self.count += 1
