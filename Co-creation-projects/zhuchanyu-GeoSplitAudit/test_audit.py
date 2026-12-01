import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from audit import Manifest
from report import html_report
from workflow import run


class AuditTests(unittest.TestCase):
    def load(self, text):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "test.csv"
            path.write_text(text, encoding="utf-8-sig")
            return Manifest.load(path)

    def setUp(self):
        self.demo = Manifest.load(Path(__file__).parent / "examples" / "tiles.csv")

    def test_demo_exact_evidence(self):
        report, _ = run(self.demo)
        actual = {(f, frozenset(m["sample_id"] for m in g["members"]))
                  for f, groups in report["before"].items() for g in groups}
        expected = {("sha256", frozenset(["T01", "E01"])),
                    ("scene_id", frozenset(["T02", "V01"])),
                    ("scene_id", frozenset(["T03", "E02"]))}
        self.assertEqual(actual, expected)

    def test_preview_preserves_test_and_original(self):
        report, candidate = run(self.demo)
        self.assertEqual({m["sample_id"] for m in report["quarantine"]}, {"T01", "T02", "T03"})
        self.assertEqual(len(self.demo.rows), 12)
        self.assertEqual([r for r in self.demo.rows if r["split"] == "test"],
                         [r for r in candidate if r["split"] == "test"])
        again, _ = run(Manifest(self.demo.fields, candidate))
        self.assertEqual(again["status"], "已检规则未发现冲突")
        self.assertFalse(again["quarantine"])

    def test_same_scene_allowed(self):
        report, candidate = run(self.demo, independent=False)
        self.assertEqual(list(report["before"]), ["sha256"])
        self.assertEqual(len(candidate), 11)

    def test_missing_fields(self):
        report, _ = run(self.load("sample_id,split\na,train\nb,test\n"))
        self.assertEqual(report["status"], "证据不完整")
        self.assertEqual(report["available"], {"sha256": 0, "scene_id": 0})
        self.assertFalse(any(report["before"].values()))

    def test_single_split(self):
        report, _ = run(self.load("sample_id,split,scene_id\na,train,X\nb,train,X\n"))
        self.assertEqual(report["status"], "可比较的划分不足")
        self.assertFalse(report["before"]["scene_id"])

    def test_validation(self):
        for data in ["sample_id,split\n", "id,split\na,val\n", "sample_id,split\na,other\n",
                     "sample_id,split\na,test\na,val\n", "sample_id,split\na\n",
                     "sample_id,split,sha256\na,val,xyz\n", "sample_id,split\n,test\n",
                     "sample_id,split,split\na,test,val\n"]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.load(data)

    def test_overlapping_groups(self):
        data = ("sample_id,split,scene_id,sha256\na,train,X," + "a"*64 +
                "\nb,val,X," + "a"*64 + "\nc,test,Y," + "a"*64 + "\n")
        report, _ = run(self.load(data))
        self.assertEqual(len(report["quarantine"]), 2)
        self.assertEqual(report["after_status"], "可比较的划分不足")

    def test_invalid_model_action(self):
        class Invalid:
            def invoke(self, messages):
                return '{"choice":"unexpected"}'
        report, _ = run(self.demo, mode="live", llm=Invalid())
        self.assertTrue(all("规则接管" in t["source"] for t in report["trace"]))
        self.assertFalse(any(report["after"].values()))

    def test_model_drives_tool_order(self):
        class Reverse:
            def invoke(self, messages):
                state = json.loads(messages[-1]["content"])
                return json.dumps({"choice": state["choices"][-1]})
        report, _ = run(self.demo, mode="live", llm=Reverse())
        self.assertEqual(report["trace"][0]["choice"], "scene_id")
        self.assertTrue(all(t["source"] == "角色选择" for t in report["trace"]))

    def test_html_escapes_manifest_values(self):
        data = "sample_id,split,scene_id\n<x>,train,<scene>\nb,test,<scene>\n"
        report, _ = run(self.load(data))
        html = html_report(report)
        self.assertIn("&lt;x&gt;", html)
        self.assertNotIn("<scene>", html)


if __name__ == "__main__":
    unittest.main()
