"""Cooperative cancellation and global stop control."""

from __future__ import annotations

import threading


class TaskCancelled(RuntimeError):
    """Raised when a global stop prevents further task work."""


class SafetyController:
    """Process-wide cooperative stop flag shared by pipelines and services."""

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._reason = ""

    def checkpoint(self, task_id: str | None = None) -> None:
        if self._stop_event.is_set():
            suffix = f" (task {task_id})" if task_id else ""
            raise TaskCancelled(f"Globally stopped{suffix}: {self._reason or 'user request'}")

    def request_global_stop(self, reason: str = "") -> None:
        with self._lock:
            self._reason = reason
            self._stop_event.set()

    def reset_global_stop(self) -> None:
        with self._lock:
            self._reason = ""
            self._stop_event.clear()

    def is_globally_stopped(self) -> bool:
        return self._stop_event.is_set()

    @property
    def reason(self) -> str:
        return self._reason
