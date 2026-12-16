"""Dry-run email connector. V1 never sends real email."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from ecom_agent.models import OutreachRecord, OutreachStatus


@dataclass(frozen=True)
class DryRunEmailConnector:
    def send(self, record: OutreachRecord) -> OutreachRecord:
        if record.dry_run is not True:
            raise ValueError("real email sending is disabled in v1")
        return record.model_copy(
            update={
                "send_status": OutreachStatus.DRY_RUN_SUCCESS,
                "send_time": datetime.now(timezone.utc),
                "error_reason": None,
            }
        )
