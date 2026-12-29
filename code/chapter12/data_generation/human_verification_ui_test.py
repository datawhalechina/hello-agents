"""第 12 章人工验证回归测试，无需启动 Gradio 服务。"""

import json
import tempfile
import unittest
from pathlib import Path

from human_verification_ui import HumanVerificationUI


class HumanVerificationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name) / "problems.json"
        self.results = self.data.with_name("problems_verifications.json")
        problems = [{"id": "a", "problem": "第一题"}, {"id": "b", "problem": "第二题"}]
        self.data.write_text(json.dumps(problems), encoding="utf-8")
        self.ui = HumanVerificationUI(str(self.data))

    def test_two_tabs_submit_the_problems_they_displayed(self):
        first = self.ui.get_current_problem()
        second = self.ui.next_problem(first[-1])
        self.assertEqual((first[1], second[1]), ("第一题", "第二题"))

        # B 已翻页并提交，A 仍在查看第一题。
        self.ui.verify_problem(2, 2, 3, 1, "rejected", "B 的意见", second[-1])
        self.ui.verify_problem(5, 5, 5, 4, "approved", "A 的意见", first[-1])

        saved = json.loads(self.results.read_text(encoding="utf-8"))
        self.assertEqual(set(saved), {"a", "b"})
        self.assertEqual(saved["a"]["total_score"], 4.75)
        self.assertEqual(saved["b"]["total_score"], 2.0)
        reloaded = HumanVerificationUI(str(self.data))
        self.assertEqual(reloaded.get_current_problem()[5:], ("A 的意见", 5, 5, 5, 4, "approved", 0))
        self.assertEqual(reloaded.next_problem(0)[5:], ("B 的意见", 2, 2, 3, 1, "rejected", 1))

    def test_navigation_preserves_boundaries_and_resets_unreviewed_fields(self):
        self.ui.verify_problem(1, 2, 3, 4, "needs_revision", "待改", 0)
        first = self.ui.get_current_problem()
        second = self.ui.next_problem(0)
        self.assertEqual(second[5:], ("", 3, 3, 3, 3, "approved", 1))
        self.assertEqual(self.ui.next_problem(1), second)
        self.assertEqual(self.ui.prev_problem(1), first)
        self.assertEqual(self.ui.prev_problem(0), first)
        self.assertEqual(self.ui.get_current_problem(), first)

    def test_invalid_or_unloaded_index_does_not_write(self):
        for index in (-1, 2, None):
            with self.subTest(index=index):
                self.ui.verify_problem(3, 3, 3, 3, "approved", "", index)
                self.assertFalse(self.results.exists())
                self.assertFalse(self.ui.verifications)

    def test_empty_dataset(self):
        self.data.write_text("[]", encoding="utf-8")
        ui = HumanVerificationUI(str(self.data))
        empty = ui.get_current_problem()
        self.assertEqual(empty[-1], -1)
        self.assertEqual(ui.next_problem(-1), empty)
        self.assertEqual(ui.prev_problem(-1), empty)
        ui.verify_problem(3, 3, 3, 3, "approved", "", empty[-1])
        self.assertFalse(self.results.exists())


if __name__ == "__main__":
    unittest.main()
