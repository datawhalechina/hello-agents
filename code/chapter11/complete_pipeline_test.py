"""离线验证完整训练脚本读取配置的方式，不加载数据集或模型。"""

import io
import json
import os
import runpy
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch


class PipelineConfigTest(unittest.TestCase):
    def setUp(self):
        chapter = Path(__file__).resolve().parent
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(temp.name)

        self.script = Path.cwd() / "example" / "06_complete_pipeline.py"
        self.script.parent.mkdir()
        self.script.write_bytes((chapter / self.script.name).read_bytes())
        config = json.loads((chapter / "config.json").read_text(encoding="utf-8"))
        config["model"]["base_model"] = "本地模型"
        config["data"]["max_samples"] = 7
        config["eval"]["max_samples"] = 3
        self.custom = json.dumps(config, ensure_ascii=False).encode("utf-8-sig")
        self.tool = Mock()
        self.tool.return_value.run.side_effect = [
            '{"dataset_size":7,"format":"sft","sample_keys":[]}',
            '{"output_dir":"sft","status":"completed"}',
            '{"accuracy":0.5,"average_reward":0.5}',
            '{"output_dir":"grpo","status":"completed"}',
            '{"accuracy":0.6,"average_reward":0.6}',
        ]

    def run_script(self, *args):
        tools = ModuleType("hello_agents.tools")
        tools.RLTrainingTool = self.tool
        modules = {"hello_agents": ModuleType("hello_agents"), "hello_agents.tools": tools}
        with (
            patch.dict(sys.modules, modules),
            patch.object(sys, "path", sys.path.copy()),
            patch.object(sys, "argv", [str(self.script), *args]),
            redirect_stdout(io.StringIO()),
        ):
            runpy.run_path(str(self.script), run_name="__main__")

    def test_default_config_is_next_to_script(self):
        config = self.script.with_name("config.json")
        config.write_bytes(self.custom)
        unrelated = Path("config.json")
        unrelated.write_bytes(b"{}")
        self.run_script()
        self.assertEqual(config.read_bytes(), self.custom)
        self.assertEqual(unrelated.read_bytes(), b"{}")
        training = self.tool.return_value.run.call_args_list[1].args[0]
        self.assertEqual(training["model_name"], "本地模型")

    def test_explicit_config_controls_training_and_evaluation(self):
        config = Path("my settings.json")
        config.write_bytes(self.custom)
        self.run_script("--config", str(config))
        calls = [call.args[0] for call in self.tool.return_value.run.call_args_list]
        self.assertEqual([call["max_samples"] for call in calls], [7, 7, 3, 7, 3])
        self.assertEqual(config.read_bytes(), self.custom)
        self.assertFalse(Path("config.json").exists())
        self.assertTrue(Path("training_results.json").is_file())

    def test_invalid_or_missing_config_stops_before_training(self):
        config = Path("broken.json")
        config.write_bytes(b"{")
        with self.assertRaises(json.JSONDecodeError):
            self.run_script("--config", str(config))
        with self.assertRaises(FileNotFoundError):
            self.run_script("--config", "missing.json")
        self.assertEqual(config.read_bytes(), b"{")
        self.tool.assert_not_called()

    def test_results_cannot_overwrite_selected_config(self):
        config = Path("training_results.json")
        config.write_bytes(self.custom)
        with self.assertRaises(ValueError):
            self.run_script("--config", str(config))
        self.assertEqual(config.read_bytes(), self.custom)
        self.tool.assert_not_called()
