"""行动项抽取：从会议转写中让 LLM 输出结构化行动项（AC-4/AC-9）。"""

from .action_items import normalize_action_items
from .json_utils import parse_json_array

ACTION_PROMPT = """你是会议纪要助手。请从会议转写中抽取行动项。
规则：
1. 只抽取原文明确布置或确认的行动项（谁、做什么、何时前完成）。
2. 原文列出的行动项要全部抽取，不要遗漏；不要把普通讨论或决议改写成行动项。
3. 每条包含 task（任务）、owner（负责人）、due（截止）、status（状态）。
4. 原文没有的字段留空，不要编造负责人或日期。
5. 只输出 JSON 数组，不要解释或 Markdown 代码围栏。

【会议转写】
{transcript}
"""


def extract_actions(transcript: str, llm=None) -> list[dict]:
    """抽取行动项并规范化（缺失字段由 normalize_action_items 填「待确认」）。"""
    if llm is None:
        from hello_agents import HelloAgentsLLM

        llm = HelloAgentsLLM()

    raw = llm.invoke(
        [{"role": "user", "content": ACTION_PROMPT.format(transcript=transcript)}]
    )
    return normalize_action_items(parse_json_array(raw))
