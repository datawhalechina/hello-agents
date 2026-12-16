"""Deterministic influencer qualification rules.

The review agent owns no network access. Every decision is derived from the
structured record and explicit configuration thresholds. Missing optional data
is flagged for manual review rather than silently treated as a failure.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ecom_agent.models import DiscoveryConfig, InfluencerRecord, ReviewStatus
from ecom_agent.tools.normalization import clean_text


@dataclass(frozen=True)
class ReviewDecision:
    decision: str
    reasons: list[str] = field(default_factory=list)
    manual_review_reasons: list[str] = field(default_factory=list)

    @property
    def expected_reason(self) -> str:
        return ";".join(self.reasons)

    @property
    def needs_manual_review(self) -> bool:
        return bool(self.manual_review_reasons)


def _matches_keyword(value: str | None, keywords: list[str]) -> bool:
    if not value or not keywords:
        return False
    haystack = value.casefold()
    return any(str(keyword).strip().casefold() in haystack for keyword in keywords if keyword.strip())


def _review_state(record: InfluencerRecord, field_name: str) -> str:
    if field_name == "avatar":
        return record.avatar_review_status.value
    if field_name == "content_share":
        return record.content_review_status.value
    return str(record.field_statuses.get(field_name, ReviewStatus.PENDING.value)).upper()


def review_influencer(record: InfluencerRecord, config: DiscoveryConfig | None = None) -> ReviewDecision:
    rules = config or DiscoveryConfig()
    reasons: list[str] = []
    manual: list[str] = []

    country = clean_text(record.country)
    if country is None:
        manual.append("missing_country")
    elif country.upper() != rules.country.strip().upper():
        reasons.append("country_mismatch")

    language = clean_text(record.language)
    if language is None:
        manual.append("missing_language")
    elif not language.casefold().startswith(rules.language.casefold()):
        reasons.append("language_mismatch")

    if record.followers is None:
        manual.append("missing_followers")
    elif record.followers < rules.followers_min:
        reasons.append("followers_below_minimum")
    elif record.followers >= rules.followers_max_exclusive:
        reasons.append("followers_at_or_above_maximum")

    niche = clean_text(record.niche)
    if niche is None:
        manual.append("missing_niche")
    elif rules.niche_keywords and not _matches_keyword(niche, rules.niche_keywords):
        reasons.append("niche_keyword_mismatch")

    if record.avg_reels_views is None:
        manual.append("missing_avg_reels_views")
    elif record.avg_reels_views < rules.avg_reels_views_min:
        reasons.append("avg_reels_views_below_minimum")

    if _matches_keyword(record.retailer_exclusion_signal, rules.retailer_exclusion_keywords):
        reasons.append("retailer_exclusion_keyword")

    risk = (clean_text(record.fake_engagement_risk) or "").casefold()
    if risk in {"high", "true", "yes", "1"}:
        reasons.append("fake_engagement_risk")

    for field_name in rules.manual_review_fields:
        state = _review_state(record, field_name)
        if state == ReviewStatus.REJECT.value:
            reasons.append(f"{field_name}_review_rejected")
        elif state != ReviewStatus.PASS.value:
            manual.append(f"{field_name}_review_pending")

    return ReviewDecision(
        decision="EXCLUDE" if reasons else "PASS",
        reasons=reasons,
        manual_review_reasons=manual,
    )


def priority_tuple(record: InfluencerRecord, config: DiscoveryConfig) -> tuple[float, ...]:
    values: dict[str, float | None] = {
        "followers": record.followers,
        "avg_reels_views": record.avg_reels_views,
        "avg_comments": record.avg_comments,
        "engagement_rate": record.engagement_rate,
    }
    return tuple(-(values.get(name) or 0.0) for name in config.sort_priority)


def config_value(config: Any, name: str, default: Any) -> Any:
    if config is None:
        return default
    if isinstance(config, dict):
        return config.get(name, default)
    return getattr(config, name, default)
