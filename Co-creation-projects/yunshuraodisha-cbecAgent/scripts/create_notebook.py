"""生成符合 HelloAgents 教程结构的中文 Jupyter Notebook。"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def markdown(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text.splitlines(keepends=True)}


def code(text: str) -> dict:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": text.splitlines(keepends=True),
    }


def main() -> None:
    notebook = {
        "cells": [
            markdown(
                "# 电商达人开发 Agent：HelloAgents 毕业设计演示\n\n"
                "本 Notebook 使用 **合成数据** 演示多智能体协作、自定义工具、文件驱动任务、"
                "筛选评估与邮件 dry-run。不会访问 Instagram，也不会发送真实邮件。\n\n"
                "建议在仓库根目录启动 Jupyter。Python 依赖见 `requirements.txt`。"
            ),
            markdown(
                "## 0. 项目简介与系统架构\n\n"
                "- HelloAgents：协调者与发现、提取、筛选、外联、工具库管理 Agent。\n"
                "- Python：任务状态、重试、规则、Excel/CSV、报告与 dry-run。\n"
                "- DSH：官方 bundle 面板与 MCP 工具，充当前端和控制层。\n"
                "- 数据：合成样例，不包含真实个人信息。"
            ),
            markdown("## 1. 环境配置"),
            code(
                "from pathlib import Path\n"
                "import json\n\n"
                "ROOT = Path.cwd()\n"
                "if not (ROOT / 'pyproject.toml').exists():\n"
                "    raise RuntimeError('请从仓库根目录运行 Notebook')\n\n"
                "from ecom_agent.config import load_configs\n"
                "from ecom_agent.task_manager import TaskManager\n"
                "from ecom_agent.safety import SafetyController\n"
                "from ecom_agent.files import FileManager\n"
                "from ecom_agent.connectors.offline import OfflineInstagramConnector\n"
                "from ecom_agent.models import AccessMode, TaskStage\n\n"
                "configs = load_configs(ROOT / 'config')\n"
                "safety = SafetyController()\n"
                "manager = TaskManager(ROOT / 'runtime' / 'notebook_state', safety)\n"
                "files = FileManager(ROOT / 'output' / 'notebook')\n"
                "connector = OfflineInstagramConnector(ROOT / 'data', AccessMode.BROWSER)\n"
                "print('配置、任务管理器与离线连接器已就绪')"
            ),
            markdown("## 2. 自定义工具定义"),
            code(
                "from hello_agents.tools import ToolRegistry\n"
                "from ecom_agent.tools.hello_tools import (\n"
                "    DedupeCandidatesTool, EmailFormatTool, ReviewInfluencerTool,\n"
                ")\n\n"
                "tool_registry = ToolRegistry()\n"
                "tool_registry.register_tool(ReviewInfluencerTool())\n"
                "tool_registry.register_tool(EmailFormatTool())\n"
                "tool_registry.register_tool(DedupeCandidatesTool())\n"
                "print(tool_registry.list_tools())"
            ),
            markdown(
                "## 3. 智能体构建\n\n"
                "默认使用 ScriptedLLM，保证无 Key 也能复现。设置 `LLM_API_KEY`、"
                "`LLM_BASE_URL`、`LLM_MODEL_ID` 后，可改为 `InfluencerAgentTeam()` 使用真实模型。"
            ),
            code(
                "from ecom_agent.agents.team import InfluencerAgentTeam, ScriptedLLM\n\n"
                "team = InfluencerAgentTeam(ScriptedLLM('offline demo'))\n"
                "print(json.dumps(team.describe(), ensure_ascii=False, indent=2))"
            ),
            markdown("## 4. 功能演示：达人发现、提取、筛选与导出"),
            code(
                "from ecom_agent.pipelines.discovery import run_discovery\n\n"
                "task = manager.create_task(TaskStage.DISCOVERY, AccessMode.BROWSER, {'target_count': 12})\n"
                "task = run_discovery(\n"
                "    task.task_id, configs['discovery'], connector, safety, manager,\n"
                "    query='', target_count=12, file_manager=files,\n"
                ")\n"
                "discovery_dir = files.task_dir(task.task_id, 'discovery')\n"
                "print(task.task_status.value, task.success_count, task.failed_count)\n"
                "print(discovery_dir)"
            ),
            code(
                "import pandas as pd\n"
                "influencers = pd.read_csv(discovery_dir / 'influencers.csv')\n"
                "influencers[['instagram_username', 'followers', 'avg_reels_views', 'email_format_status', 'priority_rank']]"
            ),
            code(
                "trace = team.run_scripted_demo(candidate_count=12, qualified_count=task.success_count)\n"
                "(discovery_dir / 'agent_trace.json').write_text(\n"
                "    json.dumps(trace, ensure_ascii=False, indent=2), encoding='utf-8'\n"
                ")\n"
                "trace"
            ),
            markdown("## 5. 性能评估：与小型合成标注集比较"),
            code(
                "from scripts.evaluate import evaluate, read_rows\n"
                "metrics = evaluate(\n"
                "    read_rows(ROOT / 'data' / 'labeled_influencers.csv'),\n"
                "    read_rows(discovery_dir / 'influencers.csv'),\n"
                ")\n"
                "print(json.dumps(metrics, ensure_ascii=False, indent=2))"
            ),
            markdown("## 6. 功能演示：邮件 dry-run，只生成不发送"),
            code(
                "from ecom_agent.pipelines.outreach import run_outreach\n\n"
                "outreach = manager.create_task(TaskStage.OUTREACH, None, {})\n"
                "outreach = run_outreach(\n"
                "    outreach.task_id, discovery_dir / 'influencers.csv',\n"
                "    ROOT / 'input' / 'campaigns' / 'campaign_001', configs['outreach'],\n"
                "    safety=safety, task_manager=manager, file_manager=files,\n"
                ")\n"
                "outreach_dir = files.task_dir(outreach.task_id, 'outreach')\n"
                "print(outreach.task_status.value, outreach.success_count, outreach.failed_count)\n"
                "pd.read_csv(outreach_dir / 'outreach_results.csv')[['instagram_username', 'subject', 'send_status']]"
            ),
            markdown("## 7. 工具库检索"),
            code(
                "from ecom_agent.tools.library import ToolLibrary\n"
                "library = ToolLibrary(ROOT / 'tool_library')\n"
                "library.search_tools('text metrics')"
            ),
            markdown(
                "## 8. 总结与展望\n\n"
                "本演示验证了：多智能体角色、HelloAgents 工具注册、确定性筛选、三次重试上限、"
                "用户名去重、邮箱格式检测、Excel/CSV 导出、评估指标、邮件 dry-run 与工具库检索。\n\n"
                "真实 Instagram 连接器和真实邮件发送不在 v1 范围内。DSH 面板与 MCP 使用同一 Python 服务。"
            ),
        ],
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.12"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    payload = json.dumps(notebook, ensure_ascii=False, indent=2)
    for relative in ["main.ipynb", "notebooks/main.ipynb"]:
        path = ROOT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(payload, encoding="utf-8")
        print(path)


if __name__ == "__main__":
    main()
