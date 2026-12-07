"""Outreach pipeline: grounded English email generation and dry-run recording."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ecom_agent.connectors.email import DryRunEmailConnector
from ecom_agent.files import FileManager
from ecom_agent.models import (
    CampaignBrief,
    EmailFormatStatus,
    InfluencerRecord,
    OutreachConfig,
    OutreachRecord,
    OutreachStatus,
    ReviewStatus,
    TaskState,
    TaskStatus,
)
from ecom_agent.pipelines.discovery import TaskPaused, TaskStopped
from ecom_agent.reports import generate_outreach_report
from ecom_agent.safety import SafetyController, TaskCancelled
from ecom_agent.task_manager import TaskManager
from ecom_agent.tools.campaign import load_campaign_brief
from ecom_agent.tools.email import is_suppressed, load_suppression_list
from ecom_agent.tools.grounding import validate_email_grounding

OUTREACH_FIELDS = [
    "instagram_username",
    "display_name",
    "email",
    "sender_email",
    "campaign_id",
    "subject",
    "email_content",
    "send_status",
    "send_time",
    "error_reason",
    "dry_run",
]


def _empty_to_none(row: dict[str, Any]) -> dict[str, Any]:
    return {key: (None if value == "" else value) for key, value in row.items()}


def load_influencers(path: str | Path) -> list[InfluencerRecord]:
    files = FileManager()
    source = Path(path)
    rows = files.read_csv(source) if source.suffix.lower() == ".csv" else files.read_xlsx(source)
    records: list[InfluencerRecord] = []
    for raw in rows:
        row = _empty_to_none(dict(raw))
        if isinstance(row.get("field_statuses"), str):
            row["field_statuses"] = json.loads(row["field_statuses"] or "{}")
        records.append(InfluencerRecord.model_validate(row))
    return records


def _render(template: str, values: dict[str, str]) -> str:
    class SafeValues(dict):
        def __missing__(self, key: str) -> str:
            return ""

    return template.format_map(SafeValues(values))


def run_outreach(
    task_id: str,
    influencer_file: str | Path,
    campaign_dir: str | Path,
    config: OutreachConfig | dict[str, Any],
    connector: DryRunEmailConnector | None = None,
    safety: SafetyController | None = None,
    task_manager: TaskManager | None = None,
    file_manager: FileManager | None = None,
) -> TaskState:
    """Generate grounded dry-run emails from an existing discovery file."""

    rules = config if isinstance(config, OutreachConfig) else OutreachConfig.model_validate(config)
    if rules.dry_run is not True or rules.email.dry_run is not True:
        raise ValueError("v1 outreach is dry-run only")
    safety = safety or SafetyController()
    task_manager = task_manager or TaskManager()
    files = file_manager or FileManager(base_dir="output")
    sender = connector or DryRunEmailConnector()
    campaign = load_campaign_brief(campaign_dir)
    influencers = load_influencers(influencer_file)
    suppression_path = rules.suppression_list_path or str(Path(campaign_dir) / "suppression.csv")
    suppression = load_suppression_list(suppression_path)

    output_dir = files.task_dir(task_id, "outreach")
    checkpoint_path = output_dir / "outreach_checkpoint.json"
    checkpoint = files.read_json(checkpoint_path) if checkpoint_path.exists() else {}
    processed = set(checkpoint.get("processed", []))
    results = checkpoint.get("results", [])
    skipped = checkpoint.get("skipped", [])

    task_manager.update_task(
        task_id,
        task_status=TaskStatus.RUNNING,
        current_step="generating",
        processed_count=len(processed),
        success_count=len(results),
        failed_count=len(skipped),
    )

    try:
        for record in influencers:
            if record.instagram_username in processed:
                continue
            current = task_manager.get_task(task_id)
            if current.task_status == TaskStatus.PAUSED:
                raise TaskPaused("task paused")
            if current.task_status == TaskStatus.CANCELLED:
                raise TaskStopped("task cancelled")
            safety.checkpoint(task_id)

            skip: dict[str, Any] | None = None
            if record.email_format_status != EmailFormatStatus.VALID_FORMAT or not record.email:
                skip = {
                    "instagram_username": record.instagram_username,
                    "email": record.email,
                    "skip_status": OutreachStatus.SKIPPED_INVALID_EMAIL.value,
                    "reason": "email is empty or not format-valid",
                }
            elif is_suppressed(record.email, suppression):
                skip = {
                    "instagram_username": record.instagram_username,
                    "email": record.email,
                    "skip_status": OutreachStatus.SKIPPED_SUPPRESSED.value,
                    "reason": "recipient is on the suppression list",
                }
            elif rules.require_manual_review and (
                record.avatar_review_status != ReviewStatus.PASS
                or record.content_review_status != ReviewStatus.PASS
            ):
                skip = {
                    "instagram_username": record.instagram_username,
                    "email": record.email,
                    "skip_status": OutreachStatus.SKIPPED_MANUAL_REVIEW.value,
                    "reason": "manual review has not passed",
                }

            if skip is not None:
                skipped.append(skip)
                processed.add(record.instagram_username)
            else:
                display_name = record.display_name or record.instagram_username
                brand_name = campaign.brand_name or campaign.campaign_id
                values = {
                    "display_name": display_name,
                    "instagram_username": record.instagram_username,
                    "niche": record.niche or "",
                    "followers": str(record.followers or ""),
                    "brand_name": brand_name,
                    "product_name": campaign.product_name,
                    "product_category": campaign.product_category,
                    "selling_points": "; ".join(campaign.selling_points),
                    "content_requirements": campaign.content_requirements or rules.content_requirements or "",
                }
                subject = _render(rules.subject_template, values)
                body = _render(rules.body_template, values)
                violations = validate_email_grounding(body, record, campaign, rules)
                if violations:
                    skipped.append(
                        {
                            "instagram_username": record.instagram_username,
                            "email": record.email,
                            "skip_status": OutreachStatus.SKIPPED_GROUNDING.value,
                            "reason": ";".join(violations),
                        }
                    )
                    processed.add(record.instagram_username)
                else:
                    draft = OutreachRecord(
                        instagram_username=record.instagram_username,
                        display_name=record.display_name,
                        email=record.email,
                        campaign_id=campaign.campaign_id,
                        subject=subject,
                        email_content=body,
                        send_status=OutreachStatus.PENDING,
                        dry_run=True,
                    )
                    results.append(sender.send(draft).model_dump(mode="json"))
                    processed.add(record.instagram_username)

            checkpoint.update({"processed": sorted(processed), "results": results, "skipped": skipped})
            files.write_json(checkpoint_path, checkpoint)
            task_manager.update_task(
                task_id,
                current_step=f"processed {len(processed)}/{len(influencers)}",
                processed_count=len(processed),
                success_count=len(results),
                failed_count=len(skipped),
            )
    except TaskPaused:
        task_manager.update_task(task_id, task_status=TaskStatus.PAUSED, current_step="paused")
        return task_manager.get_task(task_id)
    except TaskStopped:
        task_manager.update_task(task_id, task_status=TaskStatus.CANCELLED, current_step="cancelled")
        return task_manager.get_task(task_id)
    except TaskCancelled as exc:
        task_manager.update_task(
            task_id,
            task_status=TaskStatus.PAUSED,
            current_step="globally_stopped",
            error_reason=str(exc),
        )
        return task_manager.get_task(task_id)

    files.write_csv(output_dir / "outreach_results.csv", results, OUTREACH_FIELDS)
    files.write_xlsx(output_dir / "outreach_results.xlsx", results, OUTREACH_FIELDS)
    files.write_csv(
        output_dir / "skipped_recipients.csv",
        skipped,
        ["instagram_username", "email", "skip_status", "reason"],
    )
    task = task_manager.get_task(task_id)
    output_files = [
        str(output_dir / name)
        for name in ["outreach_results.csv", "outreach_results.xlsx", "skipped_recipients.csv"]
    ]
    report_path = output_dir / "outreach_report.md"
    files.write_text(
        report_path,
        generate_outreach_report(task, [OutreachRecord.model_validate(row) for row in results], skipped),
    )
    output_files.append(str(report_path))
    return task_manager.update_task(
        task_id,
        task_status=TaskStatus.COMPLETED,
        current_step="completed",
        processed_count=len(processed),
        success_count=len(results),
        failed_count=len(skipped),
        output_files=output_files,
        error_reason=None,
    )
