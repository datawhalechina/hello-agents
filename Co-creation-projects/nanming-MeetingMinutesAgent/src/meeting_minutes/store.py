"""行动项本地持久化（JSON 文件）。"""

import json
import uuid
from pathlib import Path

from .action_items import normalize_action_items


def _load(path: str | Path) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    text = p.read_text(encoding="utf-8").strip()
    if not text:
        return []
    data = json.loads(text)
    if not isinstance(data, list):
        raise ValueError("行动项存储格式错误：应为 JSON 数组")
    return data


def _save(path: str | Path, items: list[dict]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def save_action_items(
    items: list[dict],
    path: str | Path,
    meeting_id: str | None = None,
    replace_meeting: bool = False,
) -> list[dict]:
    """保存行动项，返回带 id 的新记录。

    meeting_id + replace_meeting=True 时，先删除同一会议旧记录，保证重试幂等。
    """
    existing = _load(path)
    if replace_meeting and meeting_id:
        existing = [item for item in existing if item.get("meeting_id") != meeting_id]

    saved: list[dict] = []
    for row in normalize_action_items(items):
        record = dict(row)
        record["id"] = uuid.uuid4().hex[:8]
        if meeting_id:
            record["meeting_id"] = meeting_id
        existing.append(record)
        saved.append(record)
    _save(path, existing)
    return saved


def search_action_items(
    path: str | Path,
    owner: str | None = None,
    status: str | None = None,
) -> list[dict]:
    """按负责人和/或状态查询行动项；参数为空表示不过滤。"""
    result: list[dict] = []
    for item in _load(path):
        if owner and item.get("owner") != owner:
            continue
        if status and item.get("status") != status:
            continue
        result.append(item)
    return result


def update_action_status(path: str | Path, item_id: str, status: str) -> dict | None:
    """按 id 更新行动项状态；找不到返回 None。"""
    items = _load(path)
    updated: dict | None = None
    for item in items:
        if item.get("id") == item_id:
            item["status"] = status or "待确认"
            updated = item
            break
    if updated is not None:
        _save(path, items)
    return updated
