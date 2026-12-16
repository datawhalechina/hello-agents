"""Atomic file IO and task directory helpers.

JSON is used for durable state, CSV is always written as UTF-8 with a BOM, and
XLSX output is generated with openpyxl.  Every write is first completed in a
temporary file in the destination directory and then installed with
``os.replace`` so readers never observe a partially written file.
"""

from __future__ import annotations

import csv
import json
import os
import re
import tempfile
from datetime import date, datetime, time
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from openpyxl import Workbook, load_workbook
from pydantic import BaseModel


def _json_default(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime | date | time):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, set | tuple):
        return list(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def snake_case(value: str) -> str:
    """Convert a column label to a stable snake_case header."""

    text = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", value)
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    text = re.sub(r"[\s\-]+", "_", text.strip())
    text = re.sub(r"[^A-Za-z0-9_]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_").lower()
    if not text:
        raise ValueError("CSV/XLSX field names must not be empty")
    if text[0].isdigit():
        text = f"field_{text}"
    return text


def _scalar(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime | date | time):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Mapping | list | tuple | set):
        return json.dumps(value, ensure_ascii=False, default=_json_default, sort_keys=True)
    return value


def _prepare_rows(
    rows: Iterable[Mapping[str, Any] | BaseModel],
    fieldnames: list[str] | None,
) -> tuple[list[dict[str, Any]], list[str]]:
    prepared: list[dict[str, Any]] = []
    inferred: list[str] = []
    normalize = fieldnames is None

    for row in rows:
        if isinstance(row, BaseModel):
            row = row.model_dump(mode="python")
        if not isinstance(row, Mapping):
            raise TypeError("Tabular rows must be mappings or Pydantic models")
        converted: dict[str, Any] = {}
        row_seen: set[str] = set()
        for key, value in row.items():
            name = snake_case(str(key)) if normalize else str(key)
            if not name:
                raise ValueError("Tabular field names must not be empty")
            if name in row_seen:
                raise ValueError(f"Duplicate tabular field name: {name}")
            row_seen.add(name)
            if name not in inferred:
                inferred.append(name)
            converted[name] = _scalar(value)
        prepared.append(converted)

    if fieldnames is None:
        names = inferred
    else:
        names = [str(name) for name in fieldnames]
        if any(not name for name in names):
            raise ValueError("Tabular field names must not be empty")
        if len(set(names)) != len(names):
            raise ValueError("Tabular field names must be unique")
    return prepared, names


def _fsync_directory(path: Path) -> None:
    """Best-effort directory fsync for durable rename on POSIX systems."""

    try:
        descriptor = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        os.close(descriptor)


def _atomic_text(
    path: Path,
    *,
    encoding: str,
    newline: str | None,
    writer: Callable[[Any], None],
) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding=encoding, newline=newline) as handle:
            writer(handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
        _fsync_directory(path.parent)
    except BaseException:
        try:
            temporary_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _atomic_binary(path: Path, writer: Callable[[Path], None]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    try:
        writer(temporary_path)
        with temporary_path.open("rb+") as handle:
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
        _fsync_directory(path.parent)
    except BaseException:
        try:
            temporary_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


class FileManager:
    """Filesystem operations rooted at ``base_dir`` (default: ``data``)."""

    def __init__(self, base_dir: str | Path = "data") -> None:
        self.base_dir = Path(base_dir)

    @staticmethod
    def _component(value: str | Enum, label: str) -> str:
        raw = value.value if isinstance(value, Enum) else str(value)
        if not raw or raw in {".", ".."} or "/" in raw or "\\" in raw:
            raise ValueError(f"Unsafe {label}: {raw!r}")
        return raw

    def task_dir(self, task_id: str, stage: str) -> Path:
        """Return/create ``<base_dir>/tasks/<task_id>/<stage>``."""

        task_component = self._component(task_id, "task_id")
        stage_component = self._component(stage, "stage")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", task_component):
            raise ValueError(f"Unsafe task_id: {task_component!r}")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", stage_component):
            raise ValueError(f"Unsafe stage: {stage_component!r}")
        path = self.base_dir / "tasks" / task_component / stage_component
        path.mkdir(parents=True, exist_ok=True)
        return path

    def write_text(self, path: str | Path, text: str) -> None:
        _atomic_text(Path(path), encoding="utf-8", newline=None, writer=lambda handle: handle.write(text))

    def read_text(self, path: str | Path) -> str:
        return Path(path).read_text(encoding="utf-8-sig")

    def write_json(self, path: str | Path, data: Any) -> None:
        def writer(handle: Any) -> None:
            json.dump(data, handle, ensure_ascii=False, indent=2, default=_json_default)
            handle.write("\n")

        _atomic_text(Path(path), encoding="utf-8", newline=None, writer=writer)

    def read_json(self, path: str | Path) -> Any:
        with Path(path).open("r", encoding="utf-8-sig") as handle:
            return json.load(handle)

    def write_csv(
        self,
        path: str | Path,
        rows: list[dict],
        fieldnames: list[str] | None = None,
    ) -> None:
        prepared, names = _prepare_rows(rows, fieldnames)

        def writer(handle: Any) -> None:
            if not names:
                return
            csv_writer = csv.DictWriter(handle, fieldnames=names, extrasaction="raise")
            csv_writer.writeheader()
            for row in prepared:
                csv_writer.writerow({name: row.get(name, "") for name in names})

        _atomic_text(Path(path), encoding="utf-8-sig", newline="", writer=writer)

    def read_csv(self, path: str | Path) -> list[dict]:
        with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                return []
            rows: list[dict] = []
            for row in reader:
                if None in row:
                    raise ValueError(f"Malformed CSV row has more values than headers: {path}")
                rows.append(dict(row))
            return rows

    def write_xlsx(
        self,
        path: str | Path,
        rows: list[dict],
        fieldnames: list[str] | None = None,
    ) -> None:
        prepared, names = _prepare_rows(rows, fieldnames)

        def writer(temporary_path: Path) -> None:
            workbook = Workbook()
            worksheet = workbook.active
            worksheet.title = "Sheet1"
            if names:
                worksheet.append(names)
                for row in prepared:
                    values = [row.get(name, "") for name in names]
                    worksheet.append(values)
                    # Keep untrusted strings literal instead of interpreting
                    # values beginning with '=' as spreadsheet formulas.
                    for cell in worksheet[worksheet.max_row]:
                        if isinstance(cell.value, str):
                            cell.data_type = "s"
            workbook.save(temporary_path)
            workbook.close()

        _atomic_binary(Path(path), writer)

    def read_xlsx(self, path: str | Path) -> list[dict]:
        workbook = load_workbook(Path(path), read_only=True, data_only=True)
        try:
            worksheet = workbook.active
            iterator = worksheet.iter_rows(values_only=True)
            try:
                header_row = next(iterator)
            except StopIteration:
                return []
            headers = [str(value) if value is not None else "" for value in header_row]
            if any(not header for header in headers):
                raise ValueError(f"XLSX contains an empty header: {path}")
            if len(set(headers)) != len(headers):
                raise ValueError(f"XLSX contains duplicate headers: {path}")
            rows: list[dict] = []
            for values in iterator:
                if all(value is None for value in values):
                    continue
                rows.append({header: value for header, value in zip(headers, values, strict=False)})
            return rows
        finally:
            workbook.close()


__all__ = ["FileManager", "snake_case"]
