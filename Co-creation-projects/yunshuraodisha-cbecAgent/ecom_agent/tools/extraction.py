"""Bounded, deterministic field extraction with explicit retry statuses."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ecom_agent.models import ExtractionStatus

HARD_MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class FieldExtractionResult:
    """Result of attempting one source field."""

    field_name: str
    value: Any = None
    status: ExtractionStatus = ExtractionStatus.NOT_AVAILABLE
    attempts: int = 0
    error_type: str | None = None


def bounded_attempts(requested: int) -> int:
    """Clamp a retry configuration to the non-negotiable three-attempt cap."""

    return max(1, min(int(requested), HARD_MAX_ATTEMPTS))


def extract_field_with_retry(
    field_name: str,
    extractor: Callable[[], Any],
    *,
    max_attempts: int = HARD_MAX_ATTEMPTS,
    checkpoint: Callable[[], None] | None = None,
) -> FieldExtractionResult:
    """Extract one field, retrying exceptions at most three times in total.

    A source that explicitly returns ``None`` or an empty string is recorded as
    unavailable; it is not replaced with a guessed value.  Exceptions are
    retried only within the hard cap and end as ``failed_retry_exhausted``.
    """

    limit = bounded_attempts(max_attempts)
    last_error: str | None = None
    for attempt in range(1, limit + 1):
        if checkpoint is not None:
            checkpoint()
        try:
            value = extractor()
        except Exception as exc:  # connector failures are data, not instructions
            last_error = type(exc).__name__
            continue
        if value is None or (isinstance(value, str) and not value.strip()):
            return FieldExtractionResult(
                field_name=field_name,
                status=ExtractionStatus.NOT_AVAILABLE,
                attempts=attempt,
            )
        return FieldExtractionResult(
            field_name=field_name,
            value=value,
            status=ExtractionStatus.SUCCESS,
            attempts=attempt,
        )
    return FieldExtractionResult(
        field_name=field_name,
        status=ExtractionStatus.FAILED_RETRY_EXHAUSTED,
        attempts=limit,
        error_type=last_error,
    )
