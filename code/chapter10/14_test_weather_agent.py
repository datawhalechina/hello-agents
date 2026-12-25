"""离线验证天气助手的工具调用，不访问模型或天气服务。"""

import unittest
from importlib import import_module
from unittest.mock import patch

weather = import_module("14_weather_agent")


def discover_tools(tool):
    tool._available_tools = [
        {"name": name}
        for name in ("list_supported_cities", "get_server_info", "get_weather")
    ]


class WeatherAgentTest(unittest.TestCase):
    def setUp(self):
        with (
            patch.object(weather.HelloAgentsLLM, "__init__", return_value=None),
            patch.object(weather.MCPTool, "_discover_tools", discover_tools),
        ):
            self.assistant = weather.create_weather_assistant()

    def test_tool_calls(self):
        cases = [
            ("weather_server_list_supported_cities", "list_supported_cities", {}),
            ("mcp_get_server_info", "get_server_info", {}),
            ("mcp_list_supported_cities:{}", "list_supported_cities", {}),
            ("mcp_get_weather:city=北京", "get_weather", {"city": "北京"}),
        ]
        for token, name, arguments in cases:
            responses = [f"[TOOL_CALL:{token}]", "最终回答"]
            with (
                self.subTest(token=token),
                patch.object(self.assistant.llm, "invoke", side_effect=responses) as invoke,
                patch.object(weather.MCPTool, "run", return_value="工具结果") as run,
            ):
                self.assertEqual(self.assistant.run("查询"), "最终回答")
                run.assert_called_once_with({
                    "action": "call_tool", "tool_name": name, "arguments": arguments
                })
                messages = invoke.call_args.args[0]
                self.assertNotIn(responses[0], messages[-2]["content"])
                self.assertIn("工具结果", messages[-1]["content"])

    def test_mixed_calls_keep_their_order(self):
        markers = [
            "[TOOL_CALL:mcp_get_weather:city=上海]",
            "[TOOL_CALL:weather_server_get_server_info:]",
            "[TOOL_CALL:mcp_list_supported_cities:{}]",
        ]
        calls = self.assistant._parse_tool_calls(" ".join(markers))
        self.assertEqual([call["original"] for call in calls], markers)

    def test_weather_still_requires_city(self):
        self.assertEqual(self.assistant._parse_tool_calls("[TOOL_CALL:mcp_get_weather]"), [])


if __name__ == "__main__":
    unittest.main()
