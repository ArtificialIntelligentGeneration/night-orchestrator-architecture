"""Reference FastAPI control plane for a Night Orchestrator.

This file is intentionally dependency-light and sanitized. It demonstrates the
contract and state transitions without project-specific imports or secrets.
"""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field


router = APIRouter(prefix="/night-shift", tags=["night-shift"])


class SettingsStore:
    """Minimal key-value store interface used by the API layer."""

    def get(self, key: str) -> str | None:
        raise NotImplementedError

    def set(self, key: str, value: str) -> None:
        raise NotImplementedError


def get_settings_store() -> SettingsStore:
    """Inject a database-backed store in the real application."""

    raise NotImplementedError


StoreDep = Annotated[SettingsStore, Depends(get_settings_store)]


class NightShiftStartRequest(BaseModel):
    goal: str = Field(min_length=1)
    model: str = Field(min_length=1)
    budget_cap: float | None = Field(default=None, ge=0)
    rate_limit: int | None = Field(default=None, ge=1)


class NightShiftStatusResponse(BaseModel):
    status: str
    updated_at: str


class NightShiftReportResponse(BaseModel):
    report_markdown: str
    updated_at: str | None


class NightShiftMetricsRequest(BaseModel):
    status: str
    active_task_id: str | None = None
    tasks_completed: int = Field(default=0, ge=0)
    tokens_burned: int = Field(default=0, ge=0)
    budget_spent: float = Field(default=0, ge=0)
    last_error: str | None = None


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.post("/start", response_model=NightShiftStatusResponse)
def start_night_shift(request: NightShiftStartRequest, store: StoreDep) -> NightShiftStatusResponse:
    store.set("night_shift_status", "running")
    store.set("night_shift_goal", request.goal)
    store.set("night_shift_model", request.model)
    store.set("night_shift_updated_at", now_iso())

    if request.budget_cap is not None:
        store.set("night_shift_budget_cap", str(request.budget_cap))
    if request.rate_limit is not None:
        store.set("night_shift_rate_limit", str(request.rate_limit))

    return NightShiftStatusResponse(status="running", updated_at=store.get("night_shift_updated_at") or now_iso())


@router.post("/stop", response_model=NightShiftStatusResponse)
def stop_night_shift(store: StoreDep) -> NightShiftStatusResponse:
    store.set("night_shift_status", "stopped")
    store.set("night_shift_updated_at", now_iso())
    return NightShiftStatusResponse(status="stopped", updated_at=store.get("night_shift_updated_at") or now_iso())


@router.get("/status", response_model=NightShiftStatusResponse)
def get_night_shift_status(store: StoreDep) -> NightShiftStatusResponse:
    return NightShiftStatusResponse(
        status=store.get("night_shift_status") or "stopped",
        updated_at=store.get("night_shift_updated_at") or now_iso(),
    )


@router.post("/metrics")
def post_night_shift_metrics(request: NightShiftMetricsRequest, store: StoreDep) -> dict[str, str]:
    store.set("night_shift_last_metrics", request.model_dump_json())
    store.set("night_shift_updated_at", now_iso())
    return {"status": "ok"}


@router.get("/report", response_model=NightShiftReportResponse)
def get_morning_report(store: StoreDep) -> NightShiftReportResponse:
    return NightShiftReportResponse(
        report_markdown=store.get("morning_report") or "Report has not been generated yet.",
        updated_at=store.get("morning_report_updated_at"),
    )
