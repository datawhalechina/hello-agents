"""会议转写读取、主题与元信息识别（AC-1/FR-3）。"""

import re
from pathlib import Path


def load_transcript(path: str | Path) -> str:
    """读取 UTF-8 会议转写文件。"""
    return Path(path).read_text(encoding="utf-8")


def extract_meeting_title(text: str) -> str:
    """提取转写中第一个一级标题作为会议主题；没有则返回空串。"""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return ""


def extract_meeting_meta(text: str) -> dict:
    """从转写中提取会议日期与参会人（缺失时返回空值）。"""
    date = ""
    date_match = re.search(r"会议时间[：:]\s*(\d{4}-\d{2}-\d{2})", text)
    if date_match:
        date = date_match.group(1)

    attendees: list[str] = []
    attendees_match = re.search(r"参会人[：:]\s*(.+)", text)
    if attendees_match:
        raw = attendees_match.group(1).strip()
        names = re.split(r"[、,，;；]", raw)
        attendees = [
            re.sub(r"（[^）]*）|\([^)]*\)", "", name).strip()
            for name in names
            if name.strip()
        ]
    return {"date": date, "attendees": attendees}
