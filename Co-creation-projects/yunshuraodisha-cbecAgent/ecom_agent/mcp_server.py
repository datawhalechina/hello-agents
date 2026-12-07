"""MCP Streamable HTTP surface and combined FastAPI application."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from mcp.server.fastmcp import FastMCP

from ecom_agent.api import create_app
from ecom_agent.models import AccessMode
from ecom_agent.services.runtime import AppRuntime


def create_mcp_server(runtime: AppRuntime) -> FastMCP:
    mcp = FastMCP(
        "ecom-agent",
        instructions=(
            "Tools for the ecommerce influencer agent. V1 uses synthetic offline Instagram data "
            "and dry-run email generation only. Never claim real email was sent."
        ),
        host="127.0.0.1",
        port=8765,
        streamable_http_path="/mcp",
    )

    @mcp.tool()
    def start_discovery(
        access_mode: AccessMode = AccessMode.OFFICIAL_API,
        target_count: int = 300,
        query: str = "",
        offline: bool = True,
    ) -> dict[str, Any]:
        task = runtime.start_discovery(access_mode, target_count, query, offline)
        return task.model_dump(mode="json")

    @mcp.tool()
    def start_outreach(
        influencer_file: str,
        campaign_id: str = "campaign_001",
        dry_run: bool = True,
    ) -> dict[str, Any]:
        task = runtime.start_outreach(influencer_file, campaign_id, dry_run)
        return task.model_dump(mode="json")

    @mcp.tool()
    def get_task(task_id: str) -> dict[str, Any]:
        return runtime.get_task(task_id).model_dump(mode="json")

    @mcp.tool()
    def list_tasks() -> list[dict[str, Any]]:
        return [task.model_dump(mode="json") for task in runtime.list_tasks()]

    @mcp.tool()
    def pause_task(task_id: str) -> dict[str, Any]:
        return runtime.pause_task(task_id).model_dump(mode="json")

    @mcp.tool()
    def resume_task(task_id: str) -> dict[str, Any]:
        return runtime.resume_task(task_id).model_dump(mode="json")

    @mcp.tool()
    def stop_task(task_id: str, reason: str = "") -> dict[str, Any]:
        return runtime.stop_task(task_id, reason).model_dump(mode="json")

    @mcp.tool()
    def global_stop(reason: str = "") -> dict[str, bool]:
        runtime.global_stop(reason)
        return {"stopped": True}

    @mcp.tool()
    def resume_after_global_stop() -> dict[str, bool]:
        runtime.resume_after_global_stop()
        return {"stopped": False}

    @mcp.tool()
    def get_task_report(task_id: str) -> dict[str, str]:
        return {"task_id": task_id, "report": runtime.get_task_report(task_id)}

    @mcp.tool()
    def list_output_files(task_id: str) -> list[dict[str, Any]]:
        return runtime.list_output_files(task_id)

    @mcp.tool()
    def search_tools(query: str = "") -> list[dict[str, Any]]:
        return runtime.search_tools(query)

    return mcp


def create_combined_app(runtime: AppRuntime | None = None) -> FastAPI:
    app_runtime = runtime or AppRuntime()
    app = create_app(app_runtime)
    mcp = create_mcp_server(app_runtime)

    @app.middleware("http")
    async def mcp_auth(request: Request, call_next):
        if request.url.path == "/mcp" or request.url.path.startswith("/mcp/"):
            expected = f"Bearer {os.getenv('ECOM_AGENT_TOKEN', 'local-dev-token')}"
            if request.headers.get("authorization") != expected:
                return JSONResponse(status_code=401, content={"detail": "invalid or missing bearer token"})
        return await call_next(request)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with mcp.session_manager.run():
            yield
        app_runtime.shutdown()

    app.router.lifespan_context = lifespan
    # API routes are registered first; this mount exposes the MCP route at /mcp.
    app.mount("/", mcp.streamable_http_app())
    return app
