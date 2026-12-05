"""Per-run context for tools and the agent runtime."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

from ..application.context import Context


@dataclass
class RunContext:
    app: Context
    run_id: str
    kind: str
    goal: str
    mission_id: str = ""
    max_tool_calls: int = 20
    tool_calls: int = 0
    cancel: threading.Event = field(default_factory=threading.Event)
    metadata: dict[str, Any] = field(default_factory=dict)

    def next_tool_call(self) -> None:
        if self.cancel.is_set():
            from ..domain.errors import StateError

            raise StateError("The agent run was cancelled.")
        self.tool_calls += 1
        if self.tool_calls > self.max_tool_calls:
            from ..domain.errors import StateError

            raise StateError("The agent run exceeded its tool-call budget.")
