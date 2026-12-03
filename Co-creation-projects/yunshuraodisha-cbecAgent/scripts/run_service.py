"""Run the local FastAPI + MCP service."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import uvicorn
from dotenv import load_dotenv

from ecom_agent.mcp_server import create_combined_app


def main() -> None:
    load_dotenv()
    host = os.getenv("ECOM_AGENT_HOST", "127.0.0.1")
    port = int(os.getenv("ECOM_AGENT_PORT", "8765"))
    app = create_combined_app()
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
