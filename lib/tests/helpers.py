"""Helpers shared by the library's tests."""

import asyncio
from collections.abc import Callable
import json
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).parent / "fixtures" / "status"


def load_status(name: str) -> dict[str, Any]:
    """Return a recorded status by file name."""
    return json.loads((FIXTURES / name).read_text())  # type: ignore[no-any-return]


async def until(condition: Callable[[], object], seconds: float = 2.0) -> None:
    """Wait until ``condition`` holds, failing after ``seconds``."""
    async with asyncio.timeout(seconds):
        while not condition():  # noqa: ASYNC110 - the conditions are plain values
            await asyncio.sleep(0.01)
