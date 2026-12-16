"""端到端流水线（AC-9）：读取 → 压缩 → 拆议题 → 抽行动项 → 渲染 → 审核 → 存储 → 笔记。"""

import hashlib
from datetime import datetime
from pathlib import Path

from .actions import extract_actions
from .carryover import find_carryover, render_carryover
from .compressor import compress_transcript
from .memory import MeetingMemory
from .notes import save_minutes_note
from .planner import split_topics
from .renderer import render_minutes
from .reviewer import ReviewerAgent
from .store import save_action_items
from .transcript import extract_meeting_meta, extract_meeting_title, load_transcript


def run_pipeline(
    transcript_path,
    store_path,
    notes_workspace,
    output_path,
    llm=None,
    max_chars: int = 3000,
    max_tokens: int = 300,
    enable_memory_tool: bool = False,
) -> dict:
    """跑完整会议纪要流程，返回结果字典。"""
    text = load_transcript(transcript_path)
    title = extract_meeting_title(text) or "会议纪要"
    meta_info = extract_meeting_meta(text)
    meeting_id = hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]

    memory = MeetingMemory(
        Path(notes_workspace) / "meeting_memory.json",
        enable_tool=enable_memory_tool,
    )
    previous = memory.recall(title, limit=1)

    compressed = compress_transcript(text, max_chars=max_chars, max_tokens=max_tokens)

    if llm is None:
        from hello_agents import HelloAgentsLLM

        llm = HelloAgentsLLM()

    topics = split_topics(compressed, llm=llm)
    actions = extract_actions(compressed, llm=llm)

    # 先取遗留项，再保存本次行动项；排除当前会议自己的旧记录
    carryover = find_carryover(store_path, exclude_meeting_id=meeting_id)

    meta = {
        "title": title,
        "date": meta_info["date"] or datetime.now().strftime("%Y-%m-%d"),
        "attendees": meta_info["attendees"],
    }
    minutes = render_minutes(meta, topics, actions)
    if carryover:
        minutes += "\n\n" + render_carryover(carryover)
    if previous:
        prev = previous[0]
        prev_label = prev.get("title") or prev["meeting_id"]
        minutes += (
            "\n\n## 相关历史会议\n\n"
            f"- {prev_label}：{prev['summary']}"
        )

    review = ReviewerAgent(llm=llm).review(minutes, transcript=text)
    if review["decision"] == "审核失败":
        raise RuntimeError("审核失败：" + "；".join(review["issues"]))

    # 审核通过/需修订后再落库；同一会议重试时覆盖旧行动项，避免重复
    saved = save_action_items(
        actions, store_path, meeting_id=meeting_id, replace_meeting=True
    )

    issues = "；".join(review["issues"])
    full_minutes = (
        f"{minutes}\n\n## 审核结果\n\n"
        f"- 结论：{review['decision']}\n"
        f"- 问题：{issues}\n"
    )

    save_minutes_note(full_minutes, title, notes_workspace)

    summary = "；".join(
        f"{topic['title']}：{'、'.join(topic['decisions'])}" for topic in topics
    )[:300]
    memory.remember(meeting_id, summary, title=title)

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(full_minutes, encoding="utf-8")

    return {
        "meeting_id": meeting_id,
        "minutes": full_minutes,
        "topics": topics,
        "actions": saved,
        "carryover": carryover,
        "review": review,
        "output_path": str(output),
    }
