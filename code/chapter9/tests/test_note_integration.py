"""第 9.4.4 节，检查实际发给模型的上下文。"""
import os
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


EXAMPLE = Path(__file__).resolve().parents[1] / "04_note_tool_integration.py"
ProjectAssistant = runpy.run_path(str(EXAMPLE))["ProjectAssistant"]


class NoteIntegrationTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(directory.name)

        llm = patch("hello_agents.core.llm.HelloAgentsLLM")
        self.addCleanup(llm.stop)
        self.invoke = llm.start().return_value.invoke
        self.invoke.return_value = "先锁定依赖版本。"
        self.assistant = ProjectAssistant("助手", "重构")

    def test_reload_plan_without_conversation_history(self):
        self.assistant.run("下一步计划重构业务层", note_as_action=True)

        other = ProjectAssistant("助手", "重构")
        other.run("今天做什么？")
        messages = self.invoke.call_args.args[0]
        prompt = messages[0]["content"]
        self.assertIn("[Evidence]", prompt)
        self.assertIn("下一步计划重构业务层", prompt)
        self.assertIn("先锁定依赖版本。", prompt)
        self.assertNotIn("[Context]", prompt)

    def test_priority_and_keyword_matches(self):
        for kind, title, body in [
            ("blocker", "依赖冲突", "检查 SDK 版本"),
            ("action", "待办", "补充测试"),
            ("reference", "接口文档", "说明" * 60 + "SDK"),
            ("general", "无关记录", "整理周报"),
        ]:
            self.assistant.note_tool.run({
                "action": "create", "note_type": kind, "title": title, "content": body
            })

        notes = self.assistant._retrieve_relevant_notes("sdk")
        self.assertEqual([n["title"] for n in notes], ["依赖冲突", "待办", "接口文档"])
        self.assertTrue(notes[-1]["content"].endswith("SDK"))
        self.assertEqual(self.assistant._retrieve_relevant_notes("sdk", limit=1), notes[:1])
