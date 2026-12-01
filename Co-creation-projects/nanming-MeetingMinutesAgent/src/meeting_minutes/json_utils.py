"""JSON 解析工具：从 LLM 回复中提取 JSON 数组。"""

import json
import re


def parse_json_array(text: str) -> list:
    """兼容 ```json 代码围栏，提取第一个 JSON 数组。"""
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1).strip()

    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1 or end < start:
        raise ValueError("LLM 未返回 JSON 数组")
    data = json.loads(text[start : end + 1])
    if not isinstance(data, list):
        raise ValueError("LLM 返回的 JSON 不是数组")
    return data
