"""Reference asyncio daemon for a Night Orchestrator.

The daemon reads desired state from a durable store, executes one bounded
iteration at a time, persists progress, and sleeps safely when limits are hit.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Protocol


class QuotaExceededError(Exception):
    """Raised when provider quota or budget is exhausted."""


class RateLimitSleep(Exception):
    """Raised when execution must pause until the next rate window."""


class StateStore(Protocol):
    def get_setting(self, key: str) -> str | None: ...

    def set_setting(self, key: str, value: str) -> None: ...

    def load_state(self, session_id: str) -> "NightShiftState": ...

    def save_state(self, state: "NightShiftState") -> None: ...


class Notifier(Protocol):
    def send(self, text: str) -> None: ...


@dataclass
class NightShiftState:
    session_id: str
    active_goal_id: str | None = None
    active_task_id: str | None = None
    context: dict[str, Any] = field(default_factory=dict)
    iterations_completed: int = 0
    tasks_completed: int = 0
    tokens_burned: int = 0
    budget_spent: float = 0.0
    last_error: str | None = None
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class NightShiftDaemon:
    def __init__(
        self,
        store: StateStore,
        notifier: Notifier | None = None,
        session_id: str = "singleton",
        poll_interval: float = 5.0,
    ) -> None:
        self.store = store
        self.notifier = notifier
        self.session_id = session_id
        self.poll_interval = poll_interval
        self._running = False
        self._task: asyncio.Task[None] | None = None

    @property
    def status_key(self) -> str:
        if self.session_id == "singleton":
            return "night_shift_status"
        return f"night_shift_status:{self.session_id}"

    def get_status(self) -> str:
        return self.store.get_setting(self.status_key) or "stopped"

    def set_status(self, status: str) -> None:
        self.store.set_setting(self.status_key, status)

    async def start(self) -> None:
        if self._task is not None:
            return
        self._running = True
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._running = False
        if self.get_status() == "running":
            self.generate_morning_report()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _loop(self) -> None:
        while self._running:
            status = self.get_status()
            if status == "running":
                await self.execute_iteration()
            else:
                await asyncio.sleep(self.poll_interval)

    async def execute_iteration(self) -> None:
        state = self.store.load_state(self.session_id)
        try:
            await self.run_agent_step(state)
            state.iterations_completed += 1
            state.last_error = None
            self.touch(state)
            self.store.save_state(state)
        except QuotaExceededError as exc:
            state.last_error = str(exc)
            self.touch(state)
            self.store.save_state(state)
            self.set_status("sleeping_quota")
            self.notify("Night Orchestrator paused: quota or budget exhausted.")
        except RateLimitSleep as exc:
            state.last_error = str(exc)
            self.touch(state)
            self.store.save_state(state)
            self.set_status("sleeping_rate_limit")
            self.notify("Night Orchestrator paused: rate limit window exhausted.")
        except Exception as exc:
            state.last_error = str(exc)
            self.touch(state)
            self.store.save_state(state)
            self.set_status("error")
            self.notify("Night Orchestrator stopped on an infrastructure error.")

    async def run_agent_step(self, state: NightShiftState) -> None:
        """Run one bounded planner/executor/verifier iteration.

        Production code plugs in the real agent harness here. Keep this step
        bounded so stop/retry/recovery stay predictable.
        """

        await asyncio.sleep(0)
        state.context["last_step"] = "planner-executor-verifier"

    def generate_morning_report(self) -> None:
        report = (
            "## Morning Report\n\n"
            "Night Orchestrator stopped cleanly. Persisted state is available "
            "for the next wake cycle.\n"
        )
        self.store.set_setting("morning_report", report)
        self.store.set_setting("morning_report_updated_at", datetime.now(timezone.utc).isoformat())

    def notify(self, text: str) -> None:
        if self.notifier is not None:
            self.notifier.send(text)

    @staticmethod
    def touch(state: NightShiftState) -> None:
        state.updated_at = datetime.now(timezone.utc).isoformat()
