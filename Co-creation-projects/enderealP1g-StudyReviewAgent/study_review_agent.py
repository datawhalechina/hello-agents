#!/usr/bin/env python3
"""StudyReviewAgent - 基于 HelloAgents 的智能学习与技术周报复盘助手。

整合特性：
1. 自定义 Tool（RepoScannerTool）：跨平台扫描学习/项目仓库的笔记、代码与 Git 提交记录。
2. ContextBuilder（GSSC 上下文工程）：在固定 Token 预算内组织仓库证据与历史复盘记录。
3. 多 Agent + Reflection 协作：AnalyzerAgent 分析产出 -> ReviewerAgent 反思核验 -> PlannerAgent 制定下阶段计划。
4. NoteTool 持久化：将每次复盘结论归档为结构化 Markdown 笔记，支持跨周期增量复盘。
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from hello_agents import HelloAgentsLLM, SimpleAgent
from hello_agents.context import ContextBuilder, ContextConfig, ContextPacket
from hello_agents.tools import NoteTool
from hello_agents.tools.base import Tool, ToolParameter


IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    ".idea",
    ".vscode",
    "dist",
    "build",
    "review_notes",
}


class RepoScannerTool(Tool):
    """扫描本地学习或技术项目仓库，提取阶段目录、文档标题、代码清单与近期 Git 提交。"""

    def __init__(self) -> None:
        super().__init__(
            name="repo_scanner",
            description="扫描指定本地仓库的目录、Markdown 笔记结构、代码文件与近期 Git 提交记录",
        )

    def get_parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(
                name="repo_path",
                type="string",
                description="待扫描的本地仓库绝对或相对路径",
                required=True,
            ),
            ToolParameter(
                name="max_commits",
                type="integer",
                description="提取的最近 Git 提交条数（默认 15）",
                required=False,
                default=15,
            ),
        ]

    def run(self, parameters: Dict[str, Any]) -> str:
        repo_path = Path(parameters.get("repo_path", ".")).resolve()
        max_commits = int(parameters.get("max_commits", 15))

        if not repo_path.exists() or not repo_path.is_dir():
            return json.dumps(
                {"error": f"仓库路径不存在或不是目录: {repo_path}"},
                ensure_ascii=False,
            )

        summary = {
            "repo_name": repo_path.name,
            "scanned_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "top_level_modules": self._scan_modules(repo_path),
            "recent_commits": self._read_git_log(repo_path, max_commits),
        }
        return json.dumps(summary, ensure_ascii=False, indent=2)

    def _scan_modules(self, repo_path: Path) -> List[Dict[str, Any]]:
        modules: List[Dict[str, Any]] = []
        for entry in sorted(repo_path.iterdir(), key=lambda p: p.name):
            if not entry.is_dir() or entry.name in IGNORED_DIRS or entry.name.startswith("."):
                continue

            md_files: List[Dict[str, Any]] = []
            code_files: List[str] = []
            asset_count = 0

            for root, dirs, files in os.walk(entry):
                dirs[:] = [d for d in sorted(dirs) if d not in IGNORED_DIRS and not d.startswith(".")]
                for fname in sorted(files):
                    if fname == ".env" or fname.startswith(".env.") and fname != ".env.example":
                        continue
                    fpath = Path(root) / fname
                    rel = fpath.relative_to(entry).as_posix()
                    suffix = fpath.suffix.lower()

                    if suffix == ".md":
                        md_files.append(
                            {
                                "path": rel,
                                "size_bytes": fpath.stat().st_size,
                                "headings": self._extract_headings(fpath),
                            }
                        )
                    elif suffix in {".py", ".ts", ".js", ".vue", ".ipynb", ".json"}:
                        code_files.append(rel)
                    elif suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
                        asset_count += 1

            modules.append(
                {
                    "module": entry.name,
                    "markdown_files": md_files,
                    "code_files": code_files,
                    "screenshot_or_image_count": asset_count,
                }
            )
        return modules

    @staticmethod
    def _extract_headings(md_path: Path, limit: int = 8) -> List[str]:
        headings: List[str] = []
        try:
            text = md_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return headings

        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#") and " " in stripped:
                level = len(stripped) - len(stripped.lstrip("#"))
                if level <= 2:
                    headings.append(stripped)
                    if len(headings) >= limit:
                        break
        return headings

    @staticmethod
    def _read_git_log(repo_path: Path, max_commits: int) -> List[str]:
        if not (repo_path / ".git").exists():
            return []
        try:
            proc = subprocess.run(
                ["git", "log", f"-n{max_commits}", "--pretty=format:%ad | %h | %s", "--date=short"],
                cwd=str(repo_path),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                check=False,
            )
            if proc.returncode != 0:
                return []
            return [line.strip() for line in proc.stdout.splitlines() if line.strip()]
        except Exception:
            return []


def _to_text(raw: Any) -> str:
    """兼容不同版本 HelloAgentsLLM / SimpleAgent 的字符串或消息对象返回格式。"""
    text = raw.content if hasattr(raw, "content") else str(raw)
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    return text.strip()


class StudyReviewWorkflow:
    """多智能体学习与技术周报复盘工作流。"""

    def __init__(
        self,
        repo_path: str,
        notes_dir: str = "./review_notes",
        dry_run: bool = False,
    ) -> None:
        self.repo_path = str(Path(repo_path).resolve())
        self.notes_dir = str(Path(notes_dir).resolve())
        self.dry_run = dry_run

        self.scanner = RepoScannerTool()
        self.note_tool = NoteTool(workspace=self.notes_dir)
        self.context_builder = ContextBuilder(
            config=ContextConfig(
                max_tokens=3600,
                reserve_ratio=0.15,
                min_relevance=0.0,
                enable_compression=True,
            )
        )

        self.llm: Optional[HelloAgentsLLM] = None
        if not dry_run:
            self.llm = HelloAgentsLLM()
            self.analyzer = SimpleAgent(
                name="产出分析专家",
                llm=self.llm,
                enable_tool_calling=False,
                system_prompt=(
                    "你是严谨的技术学习复盘分析师。请严格依据提供的仓库扫描证据和 Git 记录总结学习成果，"
                    "不编造未出现的文件或实验。输出结构清晰的 Markdown。"
                ),
            )
            self.reviewer = SimpleAgent(
                name="复盘反思专家",
                llm=self.llm,
                enable_tool_calling=False,
                system_prompt=(
                    "你是负责 Reflection 反思核验的评审专家。请对比原始仓库证据与初稿分析："
                    "1) 检查是否有重要模块遗漏或缺少证据支撑的表述；"
                    "2) 识别当前学习中偏薄弱、待补齐或值得深化重构的环节；"
                    "3) 输出精炼的核验结论与薄弱点清单（Markdown 格式）。"
                ),
            )
            self.planner = SimpleAgent(
                name="下阶段规划专家",
                llm=self.llm,
                enable_tool_calling=False,
                system_prompt=(
                    "你是工程导向的技术学习规划师。请结合复盘结论与薄弱点，制定下一阶段（2~4周）"
                    "可落地的学习与实战计划，每项任务需包含具体目标、实践动作和可核验的验收标准。"
                ),
            )

    def build_review_context(self) -> tuple[Dict[str, Any], str]:
        """收集仓库扫描数据与历史笔记，通过 ContextBuilder 组装受控上下文。"""
        scan_json = self.scanner.run({"repo_path": self.repo_path, "max_commits": 15})
        scan_data = json.loads(scan_json)
        if "error" in scan_data:
            raise ValueError(scan_data["error"])

        prior_notes_summary = self.note_tool.run({"action": "summary"})

        module_lines: List[str] = []
        for mod in scan_data.get("top_level_modules", []):
            md_desc = ", ".join(
                f"{m['path']}({m['size_bytes']}B)" for m in mod.get("markdown_files", [])
            ) or "无"
            code_desc = ", ".join(mod.get("code_files", [])) or "无"
            img_cnt = mod.get("screenshot_or_image_count", 0)
            module_lines.append(
                f"- **{mod['module']}** | 文档: {md_desc} | 代码/产物: {code_desc} | 截图数: {img_cnt}"
            )
            for m in mod.get("markdown_files", [])[:3]:
                if m.get("headings"):
                    module_lines.append(f"  - {m['path']} 章节: {' / '.join(m['headings'][:4])}")

        commits_text = "\n".join(scan_data.get("recent_commits", [])) or "无 Git 提交记录"

        packets = [
            ContextPacket(
                content="仓库各阶段产出清单：\n" + "\n".join(module_lines),
                metadata={"type": "task_state", "source": "RepoScannerTool"},
                relevance_score=1.0,
            ),
            ContextPacket(
                content="近期 Git 提交历史：\n" + commits_text,
                metadata={"type": "evidence", "source": "git_log"},
                relevance_score=0.95,
            ),
            ContextPacket(
                content=f"历史复盘笔记摘要：\n{prior_notes_summary}",
                metadata={"type": "evidence", "source": "NoteTool"},
                relevance_score=0.85,
            ),
        ]

        structured_context = self.context_builder.build(
            user_query="基于仓库产出和提交记录生成技术学习复盘报告与下阶段行动计划",
            system_instructions="严格依据仓库证据输出，标注具体模块和文件。",
            additional_packets=packets,
        )
        return scan_data, structured_context

    def run(self, output_path: Optional[str] = None) -> str:
        """执行完整复盘流水线并落盘笔记与 Markdown 报告。"""
        scan_data, context = self.build_review_context()
        repo_name = scan_data["repo_name"]
        today = datetime.now().strftime("%Y-%m-%d")

        if self.dry_run:
            report = (
                f"# {repo_name} 学习复盘报告（Dry-Run 校验）\n\n"
                f"- 扫描时间：{scan_data['scanned_at']}\n"
                f"- 发现模块数：{len(scan_data['top_level_modules'])}\n"
                f"- 读取提交数：{len(scan_data['recent_commits'])}\n\n"
                f"## ContextBuilder 组装结果预览\n\n```text\n{context[:1200]}\n```\n"
            )
            self._save_note(repo_name, today, report[:600])
            if output_path:
                Path(output_path).write_text(report, encoding="utf-8")
            return report

        assert self.llm is not None

        # Stage 1: 产出分析（AnalyzerAgent）
        analysis_prompt = (
            f"请基于以下经过 ContextBuilder 整理的仓库证据，撰写「阶段学习成果总览」与「核心技术栈盘点」：\n\n"
            f"{context}\n\n"
            "要求：\n"
            "1. 用 Markdown 表格梳理各阶段模块的关键产出（对应具体文档/代码文件）。\n"
            "2. 提炼 4~6 条核心工程收获（如范式、记忆检索、上下文工程、MCP 协议、实战项目等）。\n"
            "3. 语言简洁务实，避免空泛套话。"
        )
        analysis_md = _to_text(self.analyzer.run(analysis_prompt))

        # Stage 2: 反思核验（ReviewerAgent - Reflection）
        review_prompt = (
            "请对照【原始仓库证据】审阅【初稿分析】，完成反思核验：\n\n"
            f"【原始仓库证据】\n{context}\n\n"
            f"【初稿分析】\n{analysis_md}\n\n"
            "请输出：\n"
            "1. **证据一致性核查**：指出初稿中准确的部分，以及任何遗漏或表述不够严谨的细节。\n"
            "2. **当前薄弱环节与改进空间**：结合代码实践与文档覆盖度，列出 3~4 条具体短板。"
        )
        reflection_md = _to_text(self.reviewer.run(review_prompt))

        # Stage 3: 下阶段规划（PlannerAgent）
        plan_prompt = (
            "请基于以下【成果分析】与【反思薄弱点】，制定下一阶段（未来 2~4 周）的工程进阶计划：\n\n"
            f"【成果分析】\n{analysis_md}\n\n"
            f"【反思薄弱点】\n{reflection_md}\n\n"
            "要求：\n"
            "1. 给出 3~4 个按优先级排序的行动项。\n"
            "2. 每项明确：目标、具体实践任务、可量化/可运行的验收标准。"
        )
        plan_md = _to_text(self.planner.run(plan_prompt))

        report = "\n\n".join(
            [
                f"# {repo_name} 阶段学习复盘报告",
                (
                    f"> 生成日期：{today}  \n"
                    f"> 扫描模块数：{len(scan_data['top_level_modules'])} | "
                    f"参考提交数：{len(scan_data['recent_commits'])} | "
                    "驱动引擎：HelloAgents (`RepoScannerTool` + `ContextBuilder` + 3-Agent Reflection + `NoteTool`)"
                ),
                "## 一、阶段产出与技术盘点（AnalyzerAgent）",
                analysis_md,
                "## 二、证据核验与薄弱点反思（ReviewerAgent · Reflection）",
                reflection_md,
                "## 三、下阶段工程进阶计划（PlannerAgent）",
                plan_md,
            ]
        ) + "\n"

        note_res = self._save_note(
            repo_name,
            today,
            f"模块数: {len(scan_data['top_level_modules'])}\n\n{reflection_md[:800]}",
        )
        print(f"[NoteTool] {note_res.splitlines()[0] if note_res else 'saved'}")

        if output_path:
            out = Path(output_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(report, encoding="utf-8")
            print(f"[Report] 已导出复盘报告至: {out.resolve()}")

        return report

    def _save_note(self, repo_name: str, date_str: str, content: str) -> str:
        return self.note_tool.run(
            {
                "action": "create",
                "title": f"{repo_name} 复盘结论 ({date_str})",
                "content": content,
                "note_type": "conclusion",
                "tags": ["study_review", repo_name, date_str],
            }
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="StudyReviewAgent - 智能学习与技术周报复盘助手")
    parser.add_argument("--repo", default=".", help="待复盘的本地仓库路径")
    parser.add_argument("--notes-dir", default="./review_notes", help="NoteTool 持久化笔记目录")
    parser.add_argument("--output", default="sample_review_report.md", help="输出 Markdown 报告路径")
    parser.add_argument("--env-file", default=None, help="可选的 .env 文件路径")
    parser.add_argument("--dry-run", action="store_true", help="离线冒烟测试（不调用 LLM API）")
    args = parser.parse_args()

    if args.env_file:
        load_dotenv(args.env_file)
    else:
        load_dotenv()

    workflow = StudyReviewWorkflow(
        repo_path=args.repo,
        notes_dir=args.notes_dir,
        dry_run=args.dry_run,
    )
    report = workflow.run(output_path=args.output)
    print(f"[Done] 报告生成完成，总字符数: {len(report)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
