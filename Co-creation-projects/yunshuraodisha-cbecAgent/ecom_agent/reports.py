"""生成达人与外联任务的 Markdown 中文报告。"""

from __future__ import annotations

from collections import Counter
from typing import Iterable

from .models import InfluencerRecord, OutreachRecord, TaskState


def generate_discovery_report(
    task: TaskState,
    records: Iterable[InfluencerRecord],
    excluded: Iterable[dict],
    failed: Iterable[dict],
    manual_review: Iterable[dict],
) -> str:
    record_list = list(records)
    excluded_list = list(excluded)
    failed_list = list(failed)
    manual_list = list(manual_review)
    email_counts = Counter(record.email_format_status.value for record in record_list)
    exclusion_counts = Counter(str(row.get("exclusion_reason") or "未注明") for row in excluded_list)

    lines = [
        f"# 达人发现报告：{task.task_id}",
        "",
        f"- 阶段：{task.stage.value}",
        f"- 访问模式：{task.access_mode.value if task.access_mode else '不适用'}",
        f"- 任务状态：{task.task_status.value}",
        f"- 已处理数量：{task.processed_count}",
        f"- 合格数量：{len(record_list)}",
        f"- 淘汰数量：{len(excluded_list)}",
        f"- 人工审核数量：{len(manual_list)}",
        f"- 字段失败记录数：{len(failed_list)}",
        "",
        "## 邮箱格式状态",
        "",
    ]
    for status, count in sorted(email_counts.items()):
        lines.append(f"- {status}：{count}")
    lines.extend(["", "## 淘汰原因", ""])
    for reason, count in exclusion_counts.most_common():
        lines.append(f"- {reason}：{count}")
    lines.extend(["", "## 输出文件", ""])
    for path in task.output_files:
        lines.append(f"- `{path}`")
    lines.extend(
        [
            "",
            "> 邮箱格式正确不代表邮箱真实存在，也不代表邮件可以送达。",
            "",
        ]
    )
    return "\n".join(lines)


def generate_outreach_report(task: TaskState, records: Iterable[OutreachRecord], skipped: Iterable[dict]) -> str:
    record_list = list(records)
    skipped_list = list(skipped)
    status_counts = Counter(record.send_status.value for record in record_list)
    lines = [
        f"# 外联邮件 dry-run 报告：{task.task_id}",
        "",
        f"- 阶段：{task.stage.value}",
        f"- 任务状态：{task.task_status.value}",
        f"- 已生成数量：{len(record_list)}",
        f"- 跳过数量：{len(skipped_list)}",
        "- 是否发送真实邮件：否",
        "",
        "## 状态统计",
        "",
    ]
    for status, count in sorted(status_counts.items()):
        lines.append(f"- {status}：{count}")
    lines.extend(["", "## 输出文件", ""])
    for path in task.output_files:
        lines.append(f"- `{path}`")
    lines.extend(["", "> 本报告只描述 dry-run 生成结果，没有发送任何邮件。", ""])
    return "\n".join(lines)
