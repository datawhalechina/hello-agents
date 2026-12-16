"""Application runtime shared by REST and MCP transports."""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any

from ecom_agent.config import load_configs
from ecom_agent.connectors.email import DryRunEmailConnector
from ecom_agent.connectors.offline import OfflineInstagramConnector
from ecom_agent.models import AccessMode, TaskStage, TaskState, TaskStatus
from ecom_agent.pipelines.discovery import run_discovery
from ecom_agent.pipelines.outreach import run_outreach
from ecom_agent.safety import SafetyController
from ecom_agent.task_manager import TaskManager
from ecom_agent.tools.library import ToolLibrary


class AppRuntime:
    def __init__(self, config_dir: str | Path = "config", state_dir: str | Path = "runtime/task_state") -> None:
        self.configs = load_configs(config_dir)
        self.safety = SafetyController()
        self.task_manager = TaskManager(state_dir, self.safety)
        self.tool_library = ToolLibrary()
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ecom-task")
        self._futures: dict[str, Future] = {}

    def start_discovery(
        self,
        access_mode: AccessMode,
        target_count: int = 300,
        query: str = "",
        offline: bool = True,
    ) -> TaskState:
        if not offline:
            raise ValueError("live Instagram connectors are not enabled in v1; use offline=true")
        task = self.task_manager.create_task(
            TaskStage.DISCOVERY,
            access_mode,
            {
                "target_count": target_count,
                "query": query,
                "data_source": "synthetic_offline",
                "config_snapshot": self.configs["discovery"].model_dump(mode="json"),
            },
        )
        self._submit_discovery(task.task_id)
        return task

    def _submit_discovery(self, task_id: str) -> None:
        task = self.task_manager.get_task(task_id)
        connector = OfflineInstagramConnector(access_mode=task.access_mode or AccessMode.BROWSER)
        self._futures[task_id] = self._executor.submit(
            run_discovery,
            task_id,
            self.configs["discovery"],
            connector,
            self.safety,
            self.task_manager,
            str(task.context.get("query", "")),
            int(task.context.get("target_count", 300)),
        )
        self._watch_future(task_id, self._futures[task_id])

    def start_outreach(
        self,
        influencer_file: str | Path,
        campaign_id: str = "campaign_001",
        dry_run: bool = True,
    ) -> TaskState:
        if dry_run is not True:
            raise ValueError("v1 outreach is dry-run only")
        campaign_dir = Path("input/campaigns") / campaign_id
        if not campaign_dir.exists():
            raise FileNotFoundError(f"campaign not found: {campaign_dir}")
        task = self.task_manager.create_task(
            TaskStage.OUTREACH,
            None,
            {
                "influencer_file": str(influencer_file),
                "campaign_dir": str(campaign_dir),
                "campaign_id": campaign_id,
                "dry_run": True,
                "config_snapshot": self.configs["outreach"].model_dump(mode="json"),
            },
        )
        self._futures[task_id] = self._executor.submit(
            run_outreach,
            task_id,
            influencer_file,
            campaign_dir,
            self.configs["outreach"],
            DryRunEmailConnector(),
            self.safety,
            self.task_manager,
        )
        self._watch_future(task_id, self._futures[task_id])
        return task

    def _submit_outreach(self, task_id: str) -> None:
        task = self.task_manager.get_task(task_id)
        self._futures[task_id] = self._executor.submit(
            run_outreach,
            task_id,
            str(task.context["influencer_file"]),
            str(task.context["campaign_dir"]),
            self.configs["outreach"],
            DryRunEmailConnector(),
            self.safety,
            self.task_manager,
        )
        self._watch_future(task_id, self._futures[task_id])

    def _watch_future(self, task_id: str, future: Future) -> None:
        def finished(done: Future) -> None:
            if done.cancelled():
                return
            error = done.exception()
            if error is None:
                return
            current = self.task_manager.get_task(task_id)
            if current.task_status in {TaskStatus.RUNNING, TaskStatus.PENDING}:
                self.task_manager.update_task(
                    task_id,
                    task_status=TaskStatus.FAILED,
                    current_step="failed",
                    error_reason=f"{type(error).__name__}: {error}",
                )

        future.add_done_callback(finished)

    def get_task(self, task_id: str) -> TaskState:
        return self.task_manager.get_task(task_id)

    def list_tasks(self) -> list[TaskState]:
        return self.task_manager.list_tasks()

    def pause_task(self, task_id: str) -> TaskState:
        return self.task_manager.pause_task(task_id)

    def resume_task(self, task_id: str) -> TaskState:
        task = self.task_manager.resume_task(task_id)
        if task.stage == TaskStage.DISCOVERY:
            self._submit_discovery(task_id)
        else:
            self._submit_outreach(task_id)
        return task

    def stop_task(self, task_id: str, reason: str = "") -> TaskState:
        return self.task_manager.stop_task(task_id, reason)

    def global_stop(self, reason: str = "") -> None:
        self.task_manager.global_stop(reason)

    def resume_after_global_stop(self) -> None:
        self.task_manager.resume_after_global_stop()

    def get_task_report(self, task_id: str) -> str:
        task = self.get_task(task_id)
        report_name = "discovery_report.md" if task.stage == TaskStage.DISCOVERY else "outreach_report.md"
        for output in task.output_files:
            if Path(output).name == report_name and Path(output).exists():
                return Path(output).read_text(encoding="utf-8-sig")
        return "Report is not available yet."

    def list_output_files(self, task_id: str) -> list[dict[str, Any]]:
        task = self.get_task(task_id)
        files: list[dict[str, Any]] = []
        for output in task.output_files:
            path = Path(output)
            files.append(
                {
                    "path": str(path),
                    "name": path.name,
                    "exists": path.exists(),
                    "size_bytes": path.stat().st_size if path.exists() else 0,
                }
            )
        return files

    def search_tools(self, query: str) -> list[dict[str, Any]]:
        return self.tool_library.search_tools(query)

    def shutdown(self) -> None:
        self.safety.request_global_stop("service shutdown")
        self._executor.shutdown(wait=True, cancel_futures=True)
