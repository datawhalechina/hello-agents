"""Deterministic factual-grounding checks for dry-run outreach copy."""

from __future__ import annotations

import re

from ecom_agent.models import CampaignBrief, InfluencerRecord, OutreachConfig

_UNRESOLVED_PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z_][a-zA-Z0-9_]*\}")
_FORBIDDEN_PHRASES = (
    "i watched your",
    "we watched your",
    "loved your recent post",
    "existing partnership",
    "our existing partnership",
    "guaranteed results",
    "guaranteed performance",
    "cash payment",
    "discount code",
)


def validate_email_grounding(
    email_content: str,
    record: InfluencerRecord,
    brief: CampaignBrief,
    config: OutreachConfig,
) -> list[str]:
    """Return violations; an empty list means the copy passed local checks.

    This is intentionally conservative and deterministic.  It cannot prove that
    a model or template used every fact correctly, so the v1 pipeline uses a
    fixed template populated only from validated source fields.
    """

    violations: list[str] = []
    if _UNRESOLVED_PLACEHOLDER_RE.search(email_content):
        violations.append("unresolved_placeholder")
    if brief.product_name.casefold() not in email_content.casefold():
        violations.append("missing_verified_product_name")
    lowered = email_content.casefold()
    for phrase in _FORBIDDEN_PHRASES:
        if phrase in lowered:
            violations.append(f"forbidden_claim:{phrase.replace(' ', '_')}")
    for claim in config.forbidden_claims:
        normalized = str(claim).strip().casefold()
        if normalized and normalized in lowered:
            violations.append("configured_forbidden_claim")
    if brief.free_sample and "free" not in lowered:
        violations.append("missing_free_sample_disclosure")
    if record.display_name and record.display_name.casefold() not in lowered:
        violations.append("missing_verified_display_name")
    return violations
