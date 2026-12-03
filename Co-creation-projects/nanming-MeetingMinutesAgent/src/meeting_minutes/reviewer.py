"""审核 Agent（AC-8）：第 4 章 Reflection + 第 7 章 SimpleAgent。

作为第二个 Agent，对照原始转写自检纪要：遗漏、格式、行动项缺失字段。
审核结果必须严格合法；格式非法时返回「审核失败」，不能默认通过。
"""

import json
import re

VALID_DECISIONS = {"通过", "需修订"}

REVIEW_SYSTEM_PROMPT = """你是会议纪要审核员，请用 Reflection 方式对照原始转写审核纪要：
1. 是否遗漏议题、决议或行动项；
2. 格式是否完整（议题摘要、决议、行动项表）；
3. 行动项是否缺负责人/截止/状态；
4. 问题必须引用原文依据。

只输出 JSON：
{"decision": "通过" 或 "需修订", "issues": ["问题1（引用原文）", "问题2"]}
没有问题就输出 {"decision": "通过", "issues": []}。"""

REVIEW_PROMPT = """【原始会议转写】
{transcript}

【待审核纪要】
{minutes}

请对照原始转写审核，问题需引用原文依据。"""


class ReviewerAgent:
    """第二个 Agent：审核会议纪要。"""

    def __init__(self, llm) -> None:
        from hello_agents import SimpleAgent

        self.agent = SimpleAgent(
            name="会议纪要审核员",
            llm=llm,
            system_prompt=REVIEW_SYSTEM_PROMPT,
        )

    def review(self, minutes: str, transcript: str = "") -> dict:
        raw = self.agent.run(
            REVIEW_PROMPT.format(
                minutes=minutes,
                transcript=transcript or "（未提供原始转写）",
            )
        )
        return _parse_review(raw)


def _fail(message: str, raw: str) -> dict:
    return {"decision": "审核失败", "issues": [message], "raw": raw}


def _parse_review(raw: str) -> dict:
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1).strip()

    data = None
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            data = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            data = None

    if not isinstance(data, dict):
        return _fail("审核结果不是合法 JSON 对象", raw)

    decision = data.get("decision")
    if decision not in VALID_DECISIONS:
        return _fail(f"未知审核结论：{decision!r}", raw)

    issues = data.get("issues", [])
    if not isinstance(issues, list):
        return _fail("issues 字段不是数组", raw)
    issues = [str(i).strip() for i in issues if str(i).strip()]

    if decision == "通过":
        if issues:
            return _fail("结论为通过但存在问题清单", raw)
        return {"decision": "通过", "issues": ["无遗漏"], "raw": raw}

    if not issues:
        return _fail("结论为需修订但未提供具体问题", raw)
    return {"decision": "需修订", "issues": issues, "raw": raw}
