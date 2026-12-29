"""Check report persistence across sequential calls on one DeepResearchAgent."""

import sys
import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "src"), *sys.path]):
    from agent import DeepResearchAgent
    from config import Configuration


class ReportIsolationTest(unittest.TestCase):
    @staticmethod
    def research(agent, method, topic):
        if method == "run_stream":
            list(agent.run_stream(topic))
        else:
            agent.run(topic)

    def test_next_topic_does_not_overwrite_an_earlier_report(self):
        for first, second in product(("run", "run_stream"), repeat=2):
            with self.subTest(first=first, second=second), TemporaryDirectory() as workspace:
                config = Configuration(enable_notes=True, notes_workspace=workspace)
                llm = Mock()
                task = '{"tasks":[{"title":"背景","query":"背景"}]}'
                # Only the first report writer explicitly creates a conclusion note.
                llm.invoke.side_effect = [
                    task,
                    '[TOOL_CALL:note:{"action":"create","note_type":"conclusion",'
                    '"title":"研究报告：甲","content":"初稿"}]',
                    "甲的最终报告",
                    task,
                    "乙的最终报告",
                ]
                with patch.object(DeepResearchAgent, "_init_llm", return_value=llm):
                    agent = DeepResearchAgent(config)

                with patch("agent.dispatch_search", return_value=(None, [], None, "offline")):
                    self.research(agent, first, "甲")
                    # Reuse the writer's note within this run, without duplicating it.
                    (original,) = Path(workspace).glob("*.md")
                    before = original.read_bytes()
                    self.assertIn("甲的最终报告", before.decode("utf-8"))
                    self.research(agent, second, "乙")

                self.assertEqual(original.read_bytes(), before)
                (new_note,) = set(Path(workspace).glob("*.md")) - {original}
                self.assertIn("乙的最终报告", new_note.read_text(encoding="utf-8"))
