"""Compare saved PRD text within its Markdown sections."""
from __future__ import annotations

import re
from collections import Counter
from difflib import SequenceMatcher

_HEADING = re.compile(r"^ {0,3}(#{2,3})[ \t]+(.+)$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_GENERATED_AT = re.compile(
    r"生成时间[：:][ \t]*(?:未记录|\d{4}-\d{2}-\d{2}"
    r"(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?)"
)
_MAX_LINE_PAIRS = 250_000


def _blocks(markdown: str) -> dict[tuple[str, int, str | None, int], list[str]]:
    section = ("文档开头", 0)
    section_counts = Counter()
    heading_counts = Counter()
    block = []
    blocks = {(*section, None, 0): block}
    fence = None
    in_header = True

    for raw_line in markdown.splitlines():
        line = raw_line.rstrip()
        if not line:
            continue

        marker = _FENCE.match(line)
        if fence is not None:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = None
            block.append(line)
            continue
        if marker:
            fence = marker[1]
            block.append(line)
            continue

        if in_header and _GENERATED_AT.fullmatch(line):
            in_header = False
            continue
        heading = _HEADING.match(line)
        if not heading:
            block.append(line)
            continue
        in_header = False
        level, title = heading.groups()
        if level == "##":
            section_counts[title] += 1
            section = (title, section_counts[title])
            heading_counts.clear()
            key = (*section, None, 0)
        else:
            heading_counts[title] += 1
            key = (*section, title, heading_counts[title])
        block = []
        blocks[key] = block

    return blocks


def _changes(before: list[str] | None, after: list[str] | None) -> list[dict]:
    if before is None:
        return [{"type": "added", "before": [], "after": after}]
    if after is None:
        return [{"type": "removed", "before": before, "after": []}]
    if before == after:
        return []
    # SequenceMatcher can take quadratic time when a block repeats many lines.
    if len(before) * len(after) > _MAX_LINE_PAIRS:
        return [{"type": "modified", "before": before, "after": after}]
    types = {"replace": "modified", "insert": "added", "delete": "removed"}
    matcher = SequenceMatcher(None, before, after, autojunk=False)
    return [{"type": types[op], "before": before[i:j], "after": after[k:l]}
            for op, i, j, k, l in matcher.get_opcodes() if op != "equal"]


def compare_reports(previous: str, current: str) -> list[dict]:
    previous_blocks = _blocks(previous)
    current_blocks = _blocks(current)
    by_section = {}
    for key in dict.fromkeys((*current_blocks, *previous_blocks)):
        section_changes = by_section.setdefault(key[:2], [])
        changes = _changes(previous_blocks.get(key), current_blocks.get(key))
        if changes:
            section, _, heading, _ = key
            section_changes.append({"section": section, "heading": heading, "changes": changes})
    return [block for section in by_section.values() for block in section]
