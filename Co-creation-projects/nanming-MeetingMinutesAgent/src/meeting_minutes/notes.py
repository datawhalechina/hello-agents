"""会议纪要笔记：写入第 9 章 NoteTool（便于跨会话查看）。"""

from pathlib import Path


def save_minutes_note(minutes: str, title: str, workspace: str | Path) -> str:
    """把纪要保存为 NoteTool 的项目笔记，返回工具输出。"""
    from hello_agents.tools import NoteTool

    tool = NoteTool(workspace=str(workspace))
    return tool.run(
        {
            "action": "create",
            "title": title,
            "content": minutes,
            "note_type": "project",
            "tags": ["meeting", "minutes"],
        }
    )
