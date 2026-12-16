"""通过 MCPClient 调用行动项 server（课程第 10.2 章）。

用法：
    python src/meeting_minutes/mcp_client_demo.py --owner 张伟
    python src/meeting_minutes/mcp_client_demo.py --status pending --store data/action_items.json
"""

import argparse
import asyncio
import contextlib
import json
import sys
from pathlib import Path

from hello_agents.protocols import MCPClient


async def query_actions(
    owner: str = "",
    status: str = "",
    store_path: str | None = None,
) -> list[dict]:
    """启动 mcp_server.py（stdio）并查询行动项。"""
    server = str(Path(__file__).with_name("mcp_server.py"))
    env = {"MINUTES_STORE_PATH": store_path} if store_path else None
    client = MCPClient([sys.executable, server], env=env)
    async with client:
        raw = await client.call_tool(
            "search_items_tool", {"owner": owner, "status": status}
        )
    return json.loads(raw)


def main() -> int:
    parser = argparse.ArgumentParser(description="MCP 行动项查询客户端")
    parser.add_argument("--owner", default="")
    parser.add_argument("--status", default="")
    parser.add_argument("--store", default="")
    args = parser.parse_args()

    # MCPClient 会往 stdout 打印连接日志；重定向到 stderr，保证 stdout 只有 JSON
    with contextlib.redirect_stdout(sys.stderr):
        items = asyncio.run(
            query_actions(args.owner, args.status, args.store or None)
        )
    print(json.dumps(items, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
