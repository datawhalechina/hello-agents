"""遗留行动项（AC-6）：从本地存储中筛出状态不是 done 的行动项。"""

from .store import search_action_items


def find_carryover(path, exclude_meeting_id: str | None = None) -> list[dict]:
    """返回所有未完成（状态 != done）的行动项，可排除当前会议。"""
    items = [item for item in search_action_items(path) if item.get("status") != "done"]
    if exclude_meeting_id:
        items = [
            item for item in items
            if item.get("meeting_id") != exclude_meeting_id
        ]
    return items


def render_carryover(items: list[dict]) -> str:
    """把遗留行动项渲染成 Markdown 小节。"""
    lines = ["## 遗留行动项", ""]
    if not items:
        lines.append("（无）")
        return "\n".join(lines)

    lines.append("| 任务 | 负责人 | 截止 | 状态 |")
    lines.append("| --- | --- | --- | --- |")
    for item in items:
        lines.append(
            f"| {item.get('task', '')} | {item.get('owner', '')} | "
            f"{item.get('due', '')} | {item.get('status', '')} |"
        )
    return "\n".join(lines)
