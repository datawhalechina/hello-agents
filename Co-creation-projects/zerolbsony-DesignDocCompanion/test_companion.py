"""Tests for document grounding and follow-up prompt construction."""

import unittest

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


if __name__ == "__main__":
    unittest.main()
