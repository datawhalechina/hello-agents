"""Tests for document grounding and follow-up prompt construction."""

import sys
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

from companion import DesignDocCompanion


class RecordingAgent:
    """Capture prompts while returning a predictable response."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def run(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return "测试回答"


class DesignDocCompanionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.agent = RecordingAgent()
        self.companion = DesignDocCompanion(self.agent)
        self.document = "# 队列方案\n\nAPI 将任务写入消息队列。"

    def test_summarize_includes_document_and_guide_structure(self) -> None:
        response = self.companion.summarize(self.document)

        self.assertEqual(response, "测试回答")
        self.assertIn("## 方案逻辑", self.agent.prompts[-1])
        self.assertIn(self.document, self.agent.prompts[-1])

    def test_follow_up_includes_question_and_document(self) -> None:
        self.companion.ask(self.document, "为什么使用队列？")

        self.assertIn("为什么使用队列？", self.agent.prompts[-1])
        self.assertIn(self.document, self.agent.prompts[-1])
        self.assertIn("文档没有给出答案", self.agent.prompts[-1])

    def test_helloagents_factory_loads_project_env_file(self) -> None:
        fake_module = ModuleType("hello_agents")
        fake_module.HelloAgentsLLM = lambda: object()
        fake_module.SimpleAgent = lambda **kwargs: RecordingAgent()

        with (
            patch.dict(sys.modules, {"hello_agents": fake_module}),
            patch("companion.load_dotenv") as load_dotenv,
        ):
            DesignDocCompanion.from_helloagents()

        load_dotenv.assert_called_once()
        self.assertEqual(
            load_dotenv.call_args.kwargs["dotenv_path"],
            Path(__file__).with_name(".env"),
        )
        self.assertFalse(load_dotenv.call_args.kwargs["override"])


if __name__ == "__main__":
    unittest.main()
