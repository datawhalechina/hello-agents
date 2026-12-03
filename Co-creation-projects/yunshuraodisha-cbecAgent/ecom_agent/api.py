"""FastAPI REST surface for the local agent runtime."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from ecom_agent.models import AccessMode, TaskState
from ecom_agent.services.runtime import AppRuntime


class StartDiscoveryRequest(BaseModel):
    access_mode: AccessMode = AccessMode.OFFICIAL_API
    target_count: int = Field(default=300, ge=1, le=1000)
    query: str = ""
    offline: bool = True


class StartOutreachRequest(BaseModel):
    influencer_file: str
    campaign_id: str = "campaign_001"
    dry_run: bool = True


class StopRequest(BaseModel):
    reason: str = ""


def _token() -> str:
    return os.getenv("ECOM_AGENT_TOKEN", "local-dev-token")


def require_auth(authorization: str | None = Header(default=None)) -> None:
    expected = f"Bearer {_token()}"
    if authorization != expected:
        raise HTTPException(status_code=401, detail="invalid or missing bearer token")


def create_app(runtime: AppRuntime | None = None) -> FastAPI:
    app_runtime = runtime or AppRuntime()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        app_runtime.shutdown()

    app = FastAPI(title="Ecommerce Influencer Agent API", version="0.1.0", lifespan=lifespan)
    app.state.runtime = app_runtime

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "dry_run_only": True}

    @app.post("/api/v1/discovery/start", response_model=TaskState, dependencies=[Depends(require_auth)])
    def start_discovery(payload: StartDiscoveryRequest) -> TaskState:
        try:
            return app_runtime.start_discovery(
                payload.access_mode,
                payload.target_count,
                payload.query,
                payload.offline,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/v1/outreach/start", response_model=TaskState, dependencies=[Depends(require_auth)])
    def start_outreach(payload: StartOutreachRequest) -> TaskState:
        try:
            return app_runtime.start_outreach(
                payload.influencer_file,
                payload.campaign_id,
                payload.dry_run,
            )
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/v1/tasks", response_model=list[TaskState], dependencies=[Depends(require_auth)])
    def list_tasks() -> list[TaskState]:
        return app_runtime.list_tasks()

    @app.get("/api/v1/tasks/{task_id}", response_model=TaskState, dependencies=[Depends(require_auth)])
    def get_task(task_id: str) -> TaskState:
        try:
            return app_runtime.get_task(task_id)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/v1/tasks/{task_id}/pause", response_model=TaskState, dependencies=[Depends(require_auth)])
    def pause_task(task_id: str) -> TaskState:
        return app_runtime.pause_task(task_id)

    @app.post("/api/v1/tasks/{task_id}/resume", response_model=TaskState, dependencies=[Depends(require_auth)])
    def resume_task(task_id: str) -> TaskState:
        return app_runtime.resume_task(task_id)

    @app.post("/api/v1/tasks/{task_id}/stop", response_model=TaskState, dependencies=[Depends(require_auth)])
    def stop_task(task_id: str, payload: StopRequest | None = None) -> TaskState:
        return app_runtime.stop_task(task_id, payload.reason if payload else "")

    @app.post("/api/v1/global-stop", dependencies=[Depends(require_auth)])
    def global_stop(payload: StopRequest | None = None) -> dict[str, bool]:
        app_runtime.global_stop(payload.reason if payload else "")
        return {"stopped": True}

    @app.post("/api/v1/resume-after-global-stop", dependencies=[Depends(require_auth)])
    def resume_after_global_stop() -> dict[str, bool]:
        app_runtime.resume_after_global_stop()
        return {"stopped": False}

    @app.get("/api/v1/tasks/{task_id}/report", dependencies=[Depends(require_auth)])
    def get_task_report(task_id: str) -> dict[str, str]:
        return {"task_id": task_id, "report": app_runtime.get_task_report(task_id)}

    @app.get("/api/v1/tasks/{task_id}/files", dependencies=[Depends(require_auth)])
    def list_output_files(task_id: str) -> list[dict[str, Any]]:
        return app_runtime.list_output_files(task_id)

    @app.get("/api/v1/tools/search", dependencies=[Depends(require_auth)])
    def search_tools(q: str = "") -> list[dict[str, Any]]:
        return app_runtime.search_tools(q)

    return app


app = create_app()
