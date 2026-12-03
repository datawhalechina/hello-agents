"""HelloAgents-based specialist team with a deterministic scripted LLM for offline demos."""

from __future__ import annotations

import sys
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from hello_agents import HelloAgentsLLM, SimpleAgent
from hello_agents.core.llm_response import LLMResponse, LLMToolResponse, ToolCall
from hello_agents.tools import ToolRegistry

from ecom_agent.tools.hello_tools import DedupeCandidatesTool, EmailFormatTool, ReviewInfluencerTool


class ScriptedLLM:
    """Minimal HelloAgents-compatible LLM used by tests and Notebook demos."""

    def __init__(self, answer: str, tool_call: tuple[str, dict[str, Any]] | None = None) -> None:
        self.answer = answer
        self.model = "scripted-offline"
        self.tool_call = tool_call
        self._tool_used = False

    def invoke(self, messages: list[dict[str, Any]], **kwargs: Any) -> LLMResponse:
        return LLMResponse(content=self.answer, model=self.model, usage={"total_tokens": 0})

    def invoke_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        **kwargs: Any,
    ) -> LLMToolResponse:
        if self.tool_call and not self._tool_used:
            self._tool_used = True
            name, arguments = self.tool_call
            import json

            return LLMToolResponse(
                content=None,
                tool_calls=[ToolCall(id=f"call-{name}", name=name, arguments=json.dumps(arguments))],
                model=self.model,
                usage={"total_tokens": 0},
            )
        return LLMToolResponse(content=self.answer, tool_calls=[], model=self.model, usage={"total_tokens": 0})


class InfluencerAgentTeam:
    """Coordinator plus specialist agents aligned with the course project."""

    def __init__(self, llm: Any | None = None) -> None:
        self.llm = llm or HelloAgentsLLM()
        self.tool_registry = ToolRegistry()
        for tool in [ReviewInfluencerTool(), EmailFormatTool(), DedupeCandidatesTool()]:
            self.tool_registry.register_tool(tool)

        self.coordinator = SimpleAgent(
            name="协调者",
            llm=self.llm,
            system_prompt="你负责拆解电商达人任务、组织专职 Agent，并汇总可审计的阶段结果。",
            enable_tool_calling=False,
        )
        self.discovery_agent = SimpleAgent(
            name="达人发现专家",
            llm=self.llm,
            system_prompt="你负责候选账号发现与用户名去重，不得编造账号。",
            tool_registry=self.tool_registry,
            max_tool_iterations=2,
        )
        self.extraction_agent = SimpleAgent(
            name="资料提取专家",
            llm=self.llm,
            system_prompt="你负责公开资料提取，所有缺失字段必须记录状态，不得猜测。",
            tool_registry=self.tool_registry,
            max_tool_iterations=2,
        )
        self.review_agent = SimpleAgent(
            name="筛选复核专家",
            llm=self.llm,
            system_prompt="你负责应用确定性筛选规则、风险标记和人工审核清单。",
            tool_registry=self.tool_registry,
            max_tool_iterations=2,
        )
        self.outreach_agent = SimpleAgent(
            name="外联文案专家",
            llm=self.llm,
            system_prompt="你负责基于已验证资料生成英文邮件 dry-run，不得虚构事实。",
            enable_tool_calling=False,
        )
        self.tool_librarian = SimpleAgent(
            name="工具库管理员",
            llm=self.llm,
            system_prompt="你负责识别可复用工具、检查测试与秘密信息，并维护版本化工具注册表。",
            enable_tool_calling=False,
        )

    def describe(self) -> dict[str, Any]:
        return {
            "coordinator": self.coordinator.name,
            "specialists": [
                self.discovery_agent.name,
                self.extraction_agent.name,
                self.review_agent.name,
                self.outreach_agent.name,
                self.tool_librarian.name,
            ],
            "tools": list(self.tool_registry.list_tools()),
        }

    def run_scripted_demo(self, candidate_count: int, qualified_count: int) -> dict[str, str]:
        """Run every agent with a scripted LLM to demonstrate collaboration offline."""

        scripted_agents = {
            "coordinator": ("协调者", f"计划处理 {candidate_count} 个候选账号，并汇总发现与外联结果。"),
            "discovery": ("达人发现专家", f"已发现并去重 {candidate_count} 个候选账号。"),
            "extraction": ("资料提取专家", "资料提取完成；缺失字段已记录状态，未使用猜测值。"),
            "review": ("筛选复核专家", f"筛选完成，共有 {qualified_count} 个账号进入待审核列表。"),
            "outreach": ("外联文案专家", "英文邮件 dry-run 已生成；没有发送真实邮件。"),
            "tool_librarian": ("工具库管理员", "可复用工具已登记；测试失败版本不会进入可用库。"),
        }
        outputs: dict[str, str] = {}
        agent_map = {
            "coordinator": self.coordinator,
            "discovery": self.discovery_agent,
            "extraction": self.extraction_agent,
            "review": self.review_agent,
            "outreach": self.outreach_agent,
            "tool_librarian": self.tool_librarian,
        }
        for key, (name, answer) in scripted_agents.items():
            agent = agent_map[key]
            original_llm = agent.llm
            agent.llm = ScriptedLLM(answer)
            try:
                outputs[key] = agent.run(f"请汇报{name}阶段结果。")
            finally:
                agent.llm = original_llm
        return outputs
