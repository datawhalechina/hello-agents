"""Run the complete offline course demo without external platform credentials."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ecom_agent.agents.team import InfluencerAgentTeam, ScriptedLLM
from ecom_agent.config import load_configs
from ecom_agent.connectors.offline import OfflineInstagramConnector
from ecom_agent.files import FileManager
from ecom_agent.models import AccessMode, TaskStage
from ecom_agent.pipelines.discovery import run_discovery
from ecom_agent.pipelines.outreach import run_outreach
from ecom_agent.safety import SafetyController
from ecom_agent.task_manager import TaskManager
from ecom_agent.tools.library import ToolLibrary
from scripts.evaluate import evaluate, read_rows


def main() -> None:
    configs = load_configs(ROOT / "config")
    safety = SafetyController()
    manager = TaskManager(ROOT / "runtime" / "demo_state", safety)
    files = FileManager(ROOT / "output" / "demo")
    connector = OfflineInstagramConnector(ROOT / "data", AccessMode.BROWSER)

    discovery = manager.create_task(TaskStage.DISCOVERY, AccessMode.BROWSER, {"target_count": 12})
    discovery = run_discovery(
        discovery.task_id,
        configs["discovery"],
        connector,
        safety,
        manager,
        query="",
        target_count=12,
        file_manager=files,
    )
    discovery_dir = files.task_dir(discovery.task_id, "discovery")

    outreach = manager.create_task(TaskStage.OUTREACH, None, {})
    outreach = run_outreach(
        outreach.task_id,
        discovery_dir / "influencers.csv",
        ROOT / "input" / "campaigns" / "campaign_001",
        configs["outreach"],
        safety=safety,
        task_manager=manager,
        file_manager=files,
    )

    team = InfluencerAgentTeam(ScriptedLLM("offline demo"))
    agent_trace = team.run_scripted_demo(candidate_count=12, qualified_count=discovery.success_count)
    (discovery_dir / "agent_trace.json").write_text(
        json.dumps(agent_trace, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    metrics = evaluate(
        read_rows(ROOT / "data" / "labeled_influencers.csv"),
        read_rows(discovery_dir / "influencers.csv"),
    )
    metrics_path = ROOT / "output" / "demo" / "evaluation.json"
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    tools = ToolLibrary(ROOT / "tool_library")
    tool_matches = tools.search_tools("text metrics")

    print(json.dumps({
        "discovery_task_id": discovery.task_id,
        "discovery_status": discovery.task_status.value,
        "qualified": discovery.success_count,
        "excluded": discovery.failed_count,
        "outreach_task_id": outreach.task_id,
        "outreach_status": outreach.task_status.value,
        "dry_run_emails": outreach.success_count,
        "skipped_recipients": outreach.failed_count,
        "evaluation": metrics,
        "available_tools": [tool["name"] for tool in tool_matches],
        "output_dir": str(ROOT / "output" / "demo"),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
