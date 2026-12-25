"""在 Agent 中使用天气 MCP 服务器"""

import os
import re
from dotenv import load_dotenv
from hello_agents import SimpleAgent, HelloAgentsLLM
from hello_agents.tools import MCPTool

load_dotenv()


class WeatherAgent(SimpleAgent):
    def _parse_tool_calls(self, text: str) -> list:
        # 0.2.2 的解析器要求参数非空。只为两个无参工具补上 {}，保留原标记供框架移除。
        pattern = r"\[TOOL_CALL:(?:mcp|weather_server)_(list_supported_cities|get_server_info):?\]"
        calls = []
        start = 0
        for match in re.finditer(pattern, text):
            calls.extend(super()._parse_tool_calls(text[start:match.start()]))
            calls.append({
                "tool_name": f"mcp_{match.group(1)}",
                "parameters": "{}",
                "original": match.group(),
            })
            start = match.end()
        calls.extend(super()._parse_tool_calls(text[start:]))
        return calls


def create_weather_assistant():
    """创建天气助手"""
    llm = HelloAgentsLLM()

    assistant = WeatherAgent(
        name="天气助手",
        llm=llm,
        system_prompt="""你是天气助手，可以查询城市天气。
使用 mcp_get_weather 工具查询天气，支持中文城市名。
查询支持的城市时使用 [TOOL_CALL:mcp_list_supported_cities:{}]。
查询服务器信息时使用 [TOOL_CALL:mcp_get_server_info:{}]。
"""
    )

    # 添加天气 MCP 工具
    server_script = os.path.join(os.path.dirname(__file__), "14_weather_mcp_server.py")
    weather_tool = MCPTool(server_command=["python", server_script])

    # 显式展开并注册 MCP 子工具
    expanded_tools = weather_tool.get_expanded_tools()
    if not expanded_tools:
        raise RuntimeError("未发现天气 MCP 子工具，请检查服务脚本、依赖和启动日志。")

    for expanded_tool in expanded_tools:
        assistant.add_tool(expanded_tool)

    return assistant


def demo():
    """演示"""
    assistant = create_weather_assistant()

    print("\n查询北京天气：")
    response = assistant.run("北京今天天气怎么样？")
    print(f"回答: {response}\n")


def interactive():
    """交互模式"""
    assistant = create_weather_assistant()

    while True:
        user_input = input("\n你: ").strip()
        if user_input.lower() in ['quit', 'exit']:
            break
        response = assistant.run(user_input)
        print(f"助手: {response}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "demo":
        demo()
    else:
        interactive()
