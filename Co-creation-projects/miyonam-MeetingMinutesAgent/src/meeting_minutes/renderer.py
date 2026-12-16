"""会议纪要的 Markdown 渲染。

AC-3：输出会议标题、议题摘要、决议三部分，保证后两节非空。
AC-4：行动项经 normalize_action_items 规范化后再渲染，缺失字段显示「待确认」。
"""

from .action_items import normalize_action_items


def render_minutes(meta: dict, topics: list[dict], actions: list[dict]) -> str:
    """把会议元信息、议题和行动项渲染成 Markdown 纪要。"""
    lines: list[str] = []

    title = meta.get("title") or "会议纪要"
    lines.append(f"# {title}")
    lines.append("")

    if meta.get("date"):
        lines.append(f"- 日期：{meta['date']}")
    if meta.get("attendees"):
        lines.append(f"- 参会人：{'、'.join(meta['attendees'])}")
    lines.append("")

    lines.append("## 议题摘要")
    for index, topic in enumerate(topics, start=1):
        lines.append(f"### {index}. {topic.get('title', '')}")
        lines.append(topic.get("summary", ""))
        lines.append("")

    lines.append("## 决议")
    for topic in topics:
        for decision in topic.get("decisions", []):
            lines.append(f"- {decision}")
    lines.append("")

    lines.append("## 行动项")
    lines.append("| 任务 | 负责人 | 截止 | 状态 |")
    lines.append("| --- | --- | --- | --- |")
    for action in normalize_action_items(actions):
        lines.append(
            f"| {action['task']} | {action['owner']} | "
            f"{action['due']} | {action['status']} |"
        )

    return "\n".join(lines).strip() + "\n"
