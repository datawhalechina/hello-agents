"""自定义 MCP server：行动项存取（课程第 10.5 章）。

工具：
- save_items：保存行动项 JSON 数组
- search_items：按负责人/状态查询
- update_status：按 id 更新状态

客户端可用 `hello_agents.protocols.MCPClient` 连接本 server（第 10.2 章）。

运行方式：
    python harness/src/meeting_minutes/mcp_server.py
"""

import json
import os
import sys
from pathlib import Path

# 直接作为脚本运行时，把 harness/src 加入 sys.path
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hello_agents.protocols import MCPServer  # noqa: E402

from meeting_minutes.store import (  # noqa: E402
    save_action_items,
    search_action_items,
    update_action_status,
)

DEFAULT_STORE = Path(os.getenv("MINUTES_STORE_PATH", "data/action_items.json"))


def build_server(store_path: str | Path = DEFAULT_STORE) -> MCPServer:
    """构建行动项存取 MCP server。"""
    server = MCPServer(name="meeting-minutes-store", description="会议行动项存取服务")

    def save_items_tool(items_json: str) -> str:
        """保存行动项 JSON 数组，返回带 id 的记录"""
        items = json.loads(items_json)
        return json.dumps(save_action_items(items, store_path), ensure_ascii=False)

    def search_items_tool(owner: str = "", status: str = "") -> str:
        """按负责人/状态查询行动项；留空表示不过滤"""
        items = search_action_items(
            store_path, owner=owner or None, status=status or None
        )
        return json.dumps(items, ensure_ascii=False)

    def update_status_tool(item_id: str, status: str) -> str:
        """按 id 更新行动项状态"""
        updated = update_action_status(store_path, item_id, status)
        if updated is None:
            return json.dumps({"error": "not found", "id": item_id}, ensure_ascii=False)
        return json.dumps(updated, ensure_ascii=False)

    for tool in (save_items_tool, search_items_tool, update_status_tool):
        server.add_tool(tool)
    return server


if __name__ == "__main__":
    build_server().run()
