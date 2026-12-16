"""Discovery pipeline: search, extract, review, deduplicate, and export."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ecom_agent.connectors.base import InstagramConnector
from ecom_agent.files import FileManager
from ecom_agent.models import (
    AccessMode,
    DiscoveryConfig,
    EmailFormatStatus,
    ExtractionStatus,
    InfluencerRecord,
    ReviewStatus,
    TaskState,
    TaskStatus,
)
from ecom_agent.reports import generate_discovery_report
from ecom_agent.safety import SafetyController, TaskCancelled
from ecom_agent.task_manager import TaskManager
from ecom_agent.tools.dedupe import deduplicate_candidates, deduplicate_records
from ecom_agent.tools.email import validate_email_format
from ecom_agent.tools.extraction import extract_field_with_retry
from ecom_agent.tools.normalization import parse_bool, parse_float, parse_int
from ecom_agent.tools.review import priority_tuple, review_influencer

EXTRACTION_FIELDS = [
    "display_name",
    "country",
    "language",
    "niche",
    "followers",
    "avg_reels_views",
    "avg_comments",
    "engagement_rate",
    "email",
    "email_source",
    "amazon_signal",
    "retailer_exclusion_signal",
    "fake_engagement_risk",
    "avatar_review_status",
    "content_review_status",
    "source_url",
    "notes",
]

INFLUENCER_FIELDS = [
    "influencer_id",
    "instagram_username",
    "instagram_url",
    "display_name",
    "country",
    "language",
    "niche",
    "followers",
    "avg_reels_views",
    "avg_comments",
    "engagement_rate",
    "email",
    "email_source",
    "email_format_status",
    "amazon_signal",
    "retailer_exclusion_signal",
    "fake_engagement_risk",
    "avatar_review_status",
    "content_review_status",
    "source_type",
    "source_url",
    "extraction_status",
    "priority_rank",
    "exclusion_reason",
    "notes",
    "field_statuses",
]


class TaskPaused(RuntimeError):
    """Raised when a user pauses a running pipeline."""


class TaskStopped(RuntimeError):
    """Raised when a user cancels a running pipeline."""


def _coerce(field: str, value: Any) -> Any:
    if field in {"followers"}:
        return parse_int(value)
    if field in {"avg_reels_views", "avg_comments", "engagement_rate"}:
        return parse_float(value)
    if field == "amazon_signal":
        return parse_bool(value)
    if field in {"avatar_review_status", "content_review_status"}:
        text = str(value or ReviewStatus.PENDING.value).strip().upper()
        return text if text in {item.value for item in ReviewStatus} else ReviewStatus.PENDING.value
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _record_from_candidate(
    candidate: Any,
    connector: InstagramConnector,
    config: DiscoveryConfig,
    safety: SafetyController,
) -> tuple[InfluencerRecord, list[dict[str, Any]]]:
    values: dict[str, Any] = {}
    statuses: dict[str, str] = {}
    failures: list[dict[str, Any]] = []
    for field in EXTRACTION_FIELDS:
        result = extract_field_with_retry(
            field,
            lambda field=field: connector.extract_field(candidate, field),
            max_attempts=config.max_extraction_attempts,
            checkpoint=lambda: safety.checkpoint(candidate.instagram_username),
        )
        statuses[field] = result.status.value
        if result.status == ExtractionStatus.SUCCESS:
            try:
                values[field] = _coerce(field, result.value)
            except (TypeError, ValueError):
                statuses[field] = ExtractionStatus.FAILED_RETRY_EXHAUSTED.value
                failures.append(
                    {
                        "instagram_username": candidate.instagram_username,
                        "field": field,
                        "attempts": result.attempts,
                        "status": ExtractionStatus.FAILED_RETRY_EXHAUSTED.value,
                        "source_url": candidate.source_url,
                        "error": "value_parse_failed",
                    }
                )
        elif result.status != ExtractionStatus.NOT_AVAILABLE:
            failures.append(
                {
                    "instagram_username": candidate.instagram_username,
                    "field": field,
                    "attempts": result.attempts,
                    "status": result.status.value,
                    "source_url": candidate.source_url,
                    "error": result.error_type,
                }
            )

    email_status = validate_email_format(values.get("email"))
    if statuses.get("email") == ExtractionStatus.FAILED_RETRY_EXHAUSTED.value:
        email_status = EmailFormatStatus.UNEXTRACTABLE

    if all(status == ExtractionStatus.SUCCESS.value for status in statuses.values()):
        extraction_status = ExtractionStatus.SUCCESS
    elif all(status == ExtractionStatus.NOT_AVAILABLE.value for status in statuses.values()):
        extraction_status = ExtractionStatus.NOT_AVAILABLE
    else:
        extraction_status = ExtractionStatus.MANUAL_REVIEW

    return InfluencerRecord(
        instagram_username=candidate.instagram_username,
        instagram_url=values.get("source_url") or candidate.source_url,
        source_type=connector.access_mode,
        source_url=values.get("source_url") or candidate.source_url,
        email_format_status=email_status,
        extraction_status=extraction_status,
        field_statuses=statuses,
        **{key: value for key, value in values.items() if key in InfluencerRecord.model_fields and key != "source_url"},
    ), failures


def _load_checkpoint(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return FileManager().read_json(path)


def run_discovery(
    task_id: str,
    config: DiscoveryConfig | dict[str, Any],
    connector: InstagramConnector,
    safety: SafetyController,
    task_manager: TaskManager,
    query: str = "",
    target_count: int | None = None,
    file_manager: FileManager | None = None,
) -> TaskState:
    """Run or resume a discovery task using exactly one connector mode."""

    rules = config if isinstance(config, DiscoveryConfig) else DiscoveryConfig.model_validate(config)
    task = task_manager.get_task(task_id)
    if task.access_mode != connector.access_mode:
        raise ValueError("task access_mode does not match connector access_mode")

    files = file_manager or FileManager(base_dir="output")
    output_dir = files.task_dir(task_id, "discovery")
    checkpoint_path = output_dir / "discovery_checkpoint.json"
    checkpoint = _load_checkpoint(checkpoint_path)

    candidates = checkpoint.get("candidates")
    if candidates is None:
        task_manager.update_task(task_id, task_status=TaskStatus.RUNNING, current_step="searching")
        limit = target_count or int(task.context.get("target_count", 300))
        candidates = [candidate.model_dump(mode="json") for candidate in deduplicate_candidates(connector.search_candidates(query, limit))]
        checkpoint = {"candidates": candidates, "processed": [], "records": [], "excluded": [], "failed": [], "manual": []}
        files.write_json(checkpoint_path, checkpoint)

    processed = set(checkpoint.get("processed", []))
    records = checkpoint.get("records", [])
    excluded = checkpoint.get("excluded", [])
    failed = checkpoint.get("failed", [])
    manual = checkpoint.get("manual", [])

    task_manager.update_task(
        task_id,
        task_status=TaskStatus.RUNNING,
        current_step="extracting",
        processed_count=len(processed),
        success_count=len(records),
        failed_count=len(excluded),
    )

    try:
        for candidate_data in candidates:
            username = str(candidate_data["instagram_username"]).lower()
            if username in processed:
                continue
            current = task_manager.get_task(task_id)
            if current.task_status == TaskStatus.PAUSED:
                raise TaskPaused("task paused")
            if current.task_status == TaskStatus.CANCELLED:
                raise TaskStopped("task cancelled")
            safety.checkpoint(task_id)

            from ecom_agent.models import Candidate

            candidate = Candidate.model_validate(candidate_data)
            record, failures = _record_from_candidate(candidate, connector, rules, safety)
            failed.extend(failures)
            decision = review_influencer(record, rules)
            record_dict = record.model_dump(mode="json")
            if decision.decision == "EXCLUDE":
                record_dict["exclusion_reason"] = decision.expected_reason
                excluded.append(record_dict)
            else:
                if decision.needs_manual_review:
                    record_dict["notes"] = "; ".join(
                        filter(None, [record_dict.get("notes"), "manual review: " + ", ".join(decision.manual_review_reasons)])
                    )
                    manual.append(
                        {
                            "instagram_username": record.instagram_username,
                            "instagram_url": record.instagram_url,
                            "avatar_review_status": record.avatar_review_status.value,
                            "content_review_status": record.content_review_status.value,
                            "manual_reasons": ";".join(decision.manual_review_reasons),
                            "review_result": "PENDING",
                            "notes": record_dict.get("notes"),
                        }
                    )
                records.append(record_dict)

            processed.add(username)
            checkpoint.update(
                {
                    "processed": sorted(processed),
                    "records": records,
                    "excluded": excluded,
                    "failed": failed,
                    "manual": manual,
                }
            )
            files.write_json(checkpoint_path, checkpoint)
            task_manager.update_task(
                task_id,
                current_step=f"processed {len(processed)}/{len(candidates)}",
                processed_count=len(processed),
                success_count=len(records),
                failed_count=len(excluded),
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

    qualified = deduplicate_records(InfluencerRecord.model_validate(row) for row in records)
    qualified.sort(key=lambda row: priority_tuple(row, rules))
    for index, record in enumerate(qualified, start=1):
        record.priority_rank = index
    record_rows = [record.model_dump(mode="json") for record in qualified]

    files.write_csv(output_dir / "raw_candidates.csv", candidates, ["instagram_username", "source_url", "source_type", "discovered_at"])
    files.write_csv(output_dir / "influencers.csv", record_rows, INFLUENCER_FIELDS)
    files.write_xlsx(output_dir / "influencers.xlsx", record_rows, INFLUENCER_FIELDS)
    files.write_csv(output_dir / "excluded_influencers.csv", excluded, INFLUENCER_FIELDS)
    files.write_csv(output_dir / "failed_extractions.csv", failed, ["instagram_username", "field", "attempts", "status", "source_url", "error"])
    files.write_csv(output_dir / "manual_review.csv", manual, ["instagram_username", "instagram_url", "avatar_review_status", "content_review_status", "manual_reasons", "review_result", "notes"])

    task = task_manager.get_task(task_id)
    output_files = [
        str(output_dir / name)
        for name in [
            "raw_candidates.csv",
            "influencers.csv",
            "influencers.xlsx",
            "excluded_influencers.csv",
            "failed_extractions.csv",
            "manual_review.csv",
        ]
    ]
    report_path = output_dir / "discovery_report.md"
    files.write_text(report_path, generate_discovery_report(task, qualified, excluded, failed, manual))
    output_files.append(str(report_path))
    return task_manager.update_task(
        task_id,
        task_status=TaskStatus.COMPLETED,
        current_step="completed",
        processed_count=len(processed),
        success_count=len(qualified),
        failed_count=len(excluded),
        output_files=output_files,
        error_reason=None,
    )
