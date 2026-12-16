"""会议纪要笔记：写入第 9 章 NoteTool（便于跨会话查看）。

同一标题的笔记会更新而不是重复创建；正文去掉开头的 H1，避免 NoteTool 标题重复。
"""

from pathlib import Path


def save_minutes_note(minutes: str, title: str, workspace: str | Path) -> str:
    """把纪要保存为 NoteTool 的项目笔记，返回工具输出。"""
    from hello_agents.tools import NoteTool

    tool = NoteTool(workspace=str(workspace))
    content = minutes.strip()
    if content.startswith("# "):
        parts = content.split("\n", 1)
        content = parts[1].lstrip("\n") if len(parts) > 1 else ""

    tags = ["meeting", "minutes"]
    existing_id = None
    for item in getattr(tool, "notes_index", {}).get("notes", []):
        if item.get("title") == title:
            existing_id = item.get("id")
            break

    if existing_id:
        return tool.run(
            {
                "action": "update",
                "note_id": existing_id,
                "content": content,
                "tags": tags,
            }
        )

    return tool.run(
        {
            "action": "create",
            "title": title,
            "content": content,
            "note_type": "project",
            "tags": tags,
        }
    )
