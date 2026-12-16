"""Stable username deduplication for candidates and extracted records."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TypeVar

from ecom_agent.models import Candidate, InfluencerRecord
from ecom_agent.tools.normalization import normalize_username

T = TypeVar("T", Candidate, InfluencerRecord)


def _username(item: T) -> str:
    return normalize_username(item.instagram_username)


def deduplicate_candidates(candidates: Iterable[Candidate]) -> list[Candidate]:
    """Keep the first occurrence of each normalized username, preserving order."""

    seen: set[str] = set()
    unique: list[Candidate] = []
    for candidate in candidates:
        key = _username(candidate)
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
    return unique


def deduplicate_records(records: Iterable[InfluencerRecord]) -> list[InfluencerRecord]:
    """Keep the first extracted record for each normalized username."""

    seen: set[str] = set()
    unique: list[InfluencerRecord] = []
    for record in records:
        key = _username(record)
        if key in seen:
            continue
        seen.add(key)
        unique.append(record)
    return unique
