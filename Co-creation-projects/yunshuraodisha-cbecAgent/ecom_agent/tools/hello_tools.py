"""HelloAgents tool adapters around deterministic business functions."""

from __future__ import annotations

import json
from typing import Any

from hello_agents.tools import Tool, ToolParameter, ToolResponse

from ecom_agent.tools.dedupe import deduplicate_candidates
from ecom_agent.tools.email import validate_email_format
from ecom_agent.tools.review import review_influencer
from ecom_agent.models import Candidate, DiscoveryConfig, InfluencerRecord


class ReviewInfluencerTool(Tool):
    def __init__(self) -> None:
        super().__init__("review_influencer", "Apply configurable deterministic influencer qualification rules.")

    def run(self, parameters: dict[str, Any]) -> ToolResponse:
        try:
            record = InfluencerRecord.model_validate(parameters["record"])
            config = DiscoveryConfig.model_validate(parameters.get("config", {}))
            decision = review_influencer(record, config)
            payload = {
                "decision": decision.decision,
                "reasons": decision.reasons,
                "manual_review_reasons": decision.manual_review_reasons,
            }
            return ToolResponse.success(text=json.dumps(payload, ensure_ascii=False), data=payload)
        except Exception as exc:
            return ToolResponse.error(code="INVALID_INPUT", message=str(exc))

    def get_parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(name="record", type="object", description="Structured influencer record", required=True),
            ToolParameter(name="config", type="object", description="Optional discovery rule overrides", required=False),
        ]


class EmailFormatTool(Tool):
    def __init__(self) -> None:
        super().__init__("validate_email_format", "Check email syntax only; does not prove deliverability.")

    def run(self, parameters: dict[str, Any]) -> ToolResponse:
        status = validate_email_format(parameters.get("email"))
        return ToolResponse.success(text=status.value, data={"status": status.value})

    def get_parameters(self) -> list[ToolParameter]:
        return [ToolParameter(name="email", type="string", description="Email address to check", required=False)]


class DedupeCandidatesTool(Tool):
    def __init__(self) -> None:
        super().__init__("dedupe_candidates", "Deduplicate candidate usernames after normalization.")

    def run(self, parameters: dict[str, Any]) -> ToolResponse:
        candidates = [Candidate.model_validate(item) for item in parameters.get("candidates", [])]
        unique = deduplicate_candidates(candidates)
        payload = [item.model_dump(mode="json") for item in unique]
        return ToolResponse.success(text=json.dumps(payload, ensure_ascii=False), data={"candidates": payload})

    def get_parameters(self) -> list[ToolParameter]:
        return [ToolParameter(name="candidates", type="array", description="Candidate records", required=True)]
