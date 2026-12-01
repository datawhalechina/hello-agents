"""Read a split manifest and compute reproducible evidence from its metadata."""
import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

KEYS = {"sha256": "内容指纹", "scene_id": "原始场景"}
PRIORITY = {"train": 0, "val": 1, "test": 2}
FIELDS = ("sample_id", "split", "scene_id", "sha256")


@dataclass
class Manifest:
    fields: list[str]
    rows: list[dict]

    @classmethod
    def load(cls, path: Path):
        with path.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source, strict=True)
            fields = reader.fieldnames or []
            if len(fields) != len(set(fields)) or not all(x in fields for x in FIELDS[:2]):
                raise ValueError("CSV 需要唯一的列名，并包含 sample_id、split。")
            rows, seen = [], set()
            for row in reader:
                if None in row or None in row.values():
                    raise ValueError(f"第 {reader.line_num} 行的列数与表头不一致。")
                for field in FIELDS:
                    row[field] = row.get(field, "").strip()
                sample = row["sample_id"]
                if not sample or sample in seen:
                    raise ValueError(f"第 {reader.line_num} 行的 sample_id 为空或重复。")
                row["split"] = row["split"].lower()
                if row["split"] not in PRIORITY:
                    raise ValueError(f"第 {reader.line_num} 行的 split 须为 train、val 或 test。")
                row["sha256"] = row["sha256"].lower()
                if row["sha256"] and not re.fullmatch("[0-9a-f]{64}", row["sha256"]):
                    raise ValueError(f"第 {reader.line_num} 行的 sha256 须为 64 位十六进制或留空。")
                seen.add(sample)
                rows.append(row)
        if not rows:
            raise ValueError("清单至少需要一条样本记录。")
        return cls(fields, rows)


def conflicts(rows, field):
    groups = defaultdict(list)
    for row in rows:
        if row[field]:
            groups[row[field]].append(row)
    return [
        {"field": field, "value": key,
         "members": [{"sample_id": r["sample_id"], "split": r["split"]} for r in members]}
        for key, members in sorted(groups.items())
        if len({r["split"] for r in members}) > 1
    ]


def preview_quarantine(findings):
    """Within each conflicting group, retain its highest-priority split."""
    removed = {}
    for finding in findings:
        members = finding["members"]
        keep = max((m["split"] for m in members), key=PRIORITY.get)
        for member in members:
            if member["split"] != keep:
                removed[member["sample_id"]] = {
                    **member, "field": finding["field"], "value": finding["value"],
                    "retained_split": keep}
    return removed


def coverage(rows, fields):
    return {field: sum(bool(row[field]) for row in rows) for field in fields}


def verdict(rows, findings, counts):
    if any(findings.values()):
        return "发现跨划分证据"
    if len({r["split"] for r in rows}) < 2:
        return "可比较的划分不足"
    if any(n < len(rows) for n in counts.values()):
        return "证据不完整"
    return "已检规则未发现冲突"
