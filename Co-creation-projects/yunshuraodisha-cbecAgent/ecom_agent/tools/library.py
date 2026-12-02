"""Versioned tool-library registration, search, testing, and rollback."""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from ecom_agent.files import FileManager

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"(?i)(?:api[_-]?key|password|secret|token)\s*[:=]\s*['\"][^'\"]{8,}['\"]"),
    re.compile(r"(?i)authorization\s*[:=]\s*['\"]?bearer\s+[A-Za-z0-9._-]{12,}"),
]


class ToolLibraryError(RuntimeError):
    pass


class ToolLibrary:
    def __init__(self, root: str | Path = "tool_library") -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.root / "registry.yaml"
        self.files = FileManager()

    def _load_registry(self) -> dict[str, Any]:
        if not self.registry_path.exists():
            return {"version": 1, "tools": []}
        data = yaml.safe_load(self.registry_path.read_text(encoding="utf-8-sig")) or {}
        if not isinstance(data, dict) or not isinstance(data.get("tools"), list):
            raise ToolLibraryError("tool registry must contain a tools list")
        return data

    def _save_registry(self, registry: dict[str, Any]) -> None:
        self.files.write_text(self.registry_path, yaml.safe_dump(registry, allow_unicode=True, sort_keys=False))

    def _safe_path(self, path: str | Path) -> Path:
        candidate = (self.root / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()
        if self.root.resolve() not in candidate.parents and candidate != self.root.resolve():
            raise ToolLibraryError("tool path must stay inside tool_library")
        return candidate

    def scan_secrets(self, path: str | Path) -> list[str]:
        text = self._safe_path(path).read_text(encoding="utf-8-sig")
        return [pattern.pattern for pattern in SECRET_PATTERNS if pattern.search(text)]

    def search_tools(self, query: str) -> list[dict[str, Any]]:
        terms = [term.casefold() for term in query.split() if term.strip()]
        scored: list[tuple[int, dict[str, Any]]] = []
        for tool in self._load_registry()["tools"]:
            if tool.get("status") != "available":
                continue
            haystack = " ".join(
                str(tool.get(key, "")) for key in ["name", "description", "tags", "usage_notes"]
            ).casefold()
            score = sum(1 for term in terms if term in haystack)
            if score:
                scored.append((score, tool))
        return [tool for _, tool in sorted(scored, key=lambda item: (-item[0], item[1]["name"]))]

    def get_tool(self, name: str) -> dict[str, Any]:
        for tool in self._load_registry()["tools"]:
            if tool["name"] == name:
                return tool
        raise ToolLibraryError(f"tool not found: {name}")

    def register_tool(
        self,
        name: str,
        description: str,
        path: str | Path,
        inputs_schema: dict[str, Any],
        output_schema: dict[str, Any],
        dependencies: list[str] | None = None,
        tags: list[str] | None = None,
        tests: str | None = None,
        usage_notes: str = "",
        run_tests: bool = True,
    ) -> dict[str, Any]:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise ToolLibraryError("tool name must be lowercase snake_case")
        tool_path = self._safe_path(path)
        if not tool_path.exists():
            raise ToolLibraryError(f"tool implementation not found: {tool_path}")
        findings = self.scan_secrets(tool_path)
        if findings:
            raise ToolLibraryError(f"secret scan failed: {findings}")

        test_command = tests or "python -m pytest -q tests"
        test_args = shlex.split(test_command) if tests else [sys.executable, "-m", "pytest", "-q", str((self.root / "tests").resolve())]
        if run_tests:
            completed = subprocess.run(
                test_args,
                cwd=self.root,
                shell=False,
                capture_output=True,
                text=True,
                timeout=120,
            )
            if completed.returncode != 0:
                raise ToolLibraryError(f"tool tests failed: {completed.stderr or completed.stdout}")

        registry = self._load_registry()
        now = datetime.now(timezone.utc).isoformat()
        existing = next((item for item in registry["tools"] if item["name"] == name), None)
        metadata = {
            "name": name,
            "description": description,
            "path": tool_path.relative_to(self.root).as_posix(),
            "inputs_schema": inputs_schema,
            "output_schema": output_schema,
            "dependencies": dependencies or [],
            "version": "1.0.0" if existing is None else str(existing.get("version", "1.0.0")),
            "created_at": existing.get("created_at", now) if existing else now,
            "updated_at": now,
            "tags": tags or [],
            "tests": test_command,
            "git_commit": None,
            "status": "available",
            "usage_notes": usage_notes,
        }
        registry["tools"] = [item for item in registry["tools"] if item["name"] != name] + [metadata]
        self._save_registry(registry)
        return metadata

    def commit_changes(self, message: str) -> str | None:
        """Commit only tool-library files, never runtime output or credentials."""

        try:
            subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=self.root, check=True, capture_output=True)
            subprocess.run(["git", "add", "tool_library"], cwd=self.root.parent, check=True, capture_output=True)
            completed = subprocess.run(
                ["git", "commit", "-m", message],
                cwd=self.root.parent,
                check=True,
                capture_output=True,
                text=True,
            )
            return completed.stdout.strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            return None

    def rollback_tool(self, name: str, commit: str) -> dict[str, Any]:
        tool = self.get_tool(name)
        completed = subprocess.run(
            ["git", "checkout", f"{commit}^", "--", f"tool_library/{tool['path']}"],
            cwd=self.root.parent,
            check=True,
            capture_output=True,
            text=True,
        )
        return {"name": name, "restored_from": commit, "output": completed.stdout.strip()}
