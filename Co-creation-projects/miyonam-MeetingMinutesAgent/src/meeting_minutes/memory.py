"""会议摘要记忆（课程第 8 章 MemoryTool，带本地 JSON 回退）。

- 默认本地 JSON：跨运行可检索，主流程使用（无外部依赖）。
- enable_tool=True：启用 MemoryTool（episodic，Qdrant 配置来自 .env），用于测试/演示。
"""

import json
from pathlib import Path


class MeetingMemory:
    def __init__(
        self,
        path: str | Path,
        memory_types: list[str] | None = None,
        enable_tool: bool = False,
    ) -> None:
        self.path = Path(path)
        self.backend = "local"
        self.last_error = ""
        self._types = memory_types or ["episodic"]
        self._tool = self._init_tool() if enable_tool else None
        if self._tool is not None:
            self.backend = "memory_tool"

    def _init_tool(self):
        try:
            from hello_agents.memory import MemoryConfig
            from hello_agents.tools import MemoryTool

            return MemoryTool(
                user_id="meeting_minutes",
                memory_config=MemoryConfig(storage_path=str(self.path.parent)),
                memory_types=self._types,
            )
        except Exception as exc:  # 保留原因，便于测试/排查
            self.last_error = str(exc)
            return None

    def _load(self) -> list[dict]:
        if not self.path.exists():
            return []
        text = self.path.read_text(encoding="utf-8").strip()
        return json.loads(text) if text else []

    def _save(self, items: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def remember(self, meeting_id: str, summary: str, title: str | None = None) -> None:
        """持久化会议摘要（同一 meeting_id 覆盖旧记录），并写入 MemoryTool（episodic）。"""
        items = [
            item for item in self._load()
            if item.get("meeting_id") != meeting_id
        ]
        items.append(
            {
                "meeting_id": meeting_id,
                "title": title or meeting_id,
                "summary": summary,
            }
        )
        self._save(items)

        if self._tool is not None:
            self._tool.run(
                {
                    "action": "add",
                    "content": summary,
                    "memory_type": "episodic",
                    "importance": 0.7,
                }
            )

    def recall(self, query: str, limit: int = 3) -> list[dict]:
        """按字符重合度检索本地历史会议摘要（无嵌入依赖的兜底）。"""
        items = self._load()

        def score(text: str) -> int:
            return sum(1 for ch in set(query) if ch in text)

        ranked = sorted(items, key=lambda item: score(item.get("summary", "")), reverse=True)
        return [item for item in ranked if score(item.get("summary", "")) > 0][:limit]

    def recall_via_tool(self, query: str, limit: int = 3) -> str:
        """通过 MemoryTool（Qdrant episodic）检索；未启用时返回空串。"""
        if self._tool is None:
            return ""
        return self._tool.run(
            {"action": "search", "query": query, "limit": limit, "memory_type": "episodic"}
        )

    def clear(self) -> None:
        """清空 MemoryTool 中的记忆（测试用；只清当前配置的 collection）。"""
        if self._tool is not None:
            try:
                self._tool.run({"action": "clear_all"})
            except Exception:
                pass
