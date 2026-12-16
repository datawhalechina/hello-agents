"""Durable, file-backed task lifecycle management."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from .files import FileManager
from .models import AccessMode, TaskStage, TaskState, TaskStatus
from .safety import SafetyController


class TaskManager:
    """Manage task state in JSON files without a business database."""

    def __init__(self, state_dir: str | Path = "runtime/task_state", safety: SafetyController | None = None) -> None:
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.files = FileManager()
        self.safety = safety or SafetyController()
        self._lock = threading.RLock()

    def _path(self, task_id: str) -> Path:
        if not task_id or "/" in task_id or "\\" in task_id or task_id in {".", ".."}:
            raise ValueError("unsafe task_id")
        return self.state_dir / f"{task_id}.json"

    def create_task(
        self,
        stage: TaskStage,
        access_mode: AccessMode | None,
        context: dict[str, Any] | None = None,
    ) -> TaskState:
        task = TaskState(
            task_id=uuid4().hex,
            stage=stage,
            access_mode=access_mode,
            context=context or {},
            task_status=TaskStatus.PENDING,
        )
        with self._lock:
            self.files.write_json(self._path(task.task_id), task.model_dump(mode="json"))
        return task

    def get_task(self, task_id: str) -> TaskState:
        path = self._path(task_id)
        if not path.exists():
            raise FileNotFoundError(f"task not found: {task_id}")
        return TaskState.model_validate(self.files.read_json(path))

    def list_tasks(self) -> list[TaskState]:
        tasks: list[TaskState] = []
        for path in sorted(self.state_dir.glob("*.json"), reverse=True):
            try:
                tasks.append(TaskState.model_validate(self.files.read_json(path)))
            except Exception:
                # A corrupt state file must be visible to operations, not silently
                # treated as a completed task.
                continue
        return tasks

    def update_task(self, task_id: str, **changes: Any) -> TaskState:
        with self._lock:
            task = self.get_task(task_id)
            if "updated_at" not in changes:
                changes["updated_at"] = datetime.now(timezone.utc)
            updated = TaskState.model_validate({**task.model_dump(mode="python"), **changes})
            self.files.write_json(self._path(task_id), updated.model_dump(mode="json"))
            return updated

    def pause_task(self, task_id: str) -> TaskState:
        return self.update_task(
            task_id,
            task_status=TaskStatus.PAUSED,
            current_step="paused_by_user",
        )

    def resume_task(self, task_id: str) -> TaskState:
        if self.safety.is_globally_stopped():
            raise RuntimeError("global stop is active; resume_after_global_stop first")
        return self.update_task(
            task_id,
            task_status=TaskStatus.RUNNING,
            current_step="resumed",
            error_reason=None,
        )

    def stop_task(self, task_id: str, reason: str = "") -> TaskState:
        return self.update_task(
            task_id,
            task_status=TaskStatus.CANCELLED,
            current_step="cancelled",
            error_reason=reason or "cancelled by user",
        )

    def global_stop(self, reason: str = "") -> None:
        self.safety.request_global_stop(reason)
        for task in self.list_tasks():
            if task.task_status in {TaskStatus.RUNNING, TaskStatus.PENDING}:
                self.pause_task(task.task_id)
                self.update_task(task.task_id, error_reason=reason or "global stop")

    def resume_after_global_stop(self) -> None:
        self.safety.reset_global_stop()

    def is_globally_stopped(self) -> bool:
        return self.safety.is_globally_stopped()
