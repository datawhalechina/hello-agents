"""议题拆解：Plan-and-Solve（第 4 章）+ HelloAgentsLLM（第 7 章）。

两步调用：
1. Plan：让 LLM 先给出提取计划；
2. Solve：把计划 + 会议转写一起给 LLM，要求输出 JSON 议题数组。
"""

from .json_utils import parse_json_array


PLAN_PROMPT = """你是会议纪要助手。请为下面的任务制定一个简短的提取计划（2-4 步）：
任务：从会议转写中拆出议题，并提取每个议题的讨论摘要与决议。
只输出计划步骤，不要输出其他内容。"""

SOLVE_PROMPT = """你是会议纪要助手。请按下面的计划处理会议转写。

【计划】
{plan}

【会议转写】
{transcript}

要求：
1. 识别出所有议题（示例会议应有 3 个议题）。
2. 每个议题输出：title（议题名）、summary（讨论摘要，1-3 句，保留原文关键数字，如销售额/目标/预算）、decisions（决议列表，没有则空列表）。
3. 只输出 JSON 数组，不要输出解释或 Markdown 代码围栏。

输出格式：
[{{"title": "...", "summary": "...", "decisions": ["..."]}}]
"""


def _invoke(llm, prompt: str) -> str:
    return llm.invoke([{"role": "user", "content": prompt}])


def _normalize_topics(data: list) -> list[dict]:
    topics: list[dict] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "")).strip()
        if not title:
            continue
        summary = str(item.get("summary", "")).strip()
        decisions = item.get("decisions") or []
        if isinstance(decisions, str):
            decisions = [decisions]
        decisions = [str(d).strip() for d in decisions if str(d).strip()]
        topics.append({"title": title, "summary": summary, "decisions": decisions})
    return topics


def split_topics(transcript: str, llm=None) -> list[dict]:
    """用 Plan-and-Solve 把会议转写拆成议题列表。

    Args:
        transcript: 会议转写全文。
        llm: 可选，需实现 invoke(messages)；默认使用 HelloAgentsLLM。
    """
    if llm is None:
        from hello_agents import HelloAgentsLLM  # 第 7 章框架

        llm = HelloAgentsLLM()

    plan = _invoke(llm, PLAN_PROMPT)
    raw = _invoke(llm, SOLVE_PROMPT.format(plan=plan, transcript=transcript))
    return _normalize_topics(parse_json_array(raw))
