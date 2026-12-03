"""Official Instagram API connector placeholder.

The official API's real permissions must be verified before implementation.
Unsupported fields are reported as unavailable rather than guessed.
"""

from __future__ import annotations

from typing import Any

from ecom_agent.connectors.base import InstagramConnector
from ecom_agent.models import AccessMode, Candidate


class OfficialApiInstagramConnector:
    access_mode = AccessMode.OFFICIAL_API

    def search_candidates(self, query: str, limit: int) -> list[Candidate]:
        raise NotImplementedError(
            "Official API connector requires verified app permissions and scopes; "
            "use OfflineInstagramConnector for the course demo."
        )

    def extract_field(self, candidate: Candidate, field_name: str) -> Any:
        raise NotImplementedError("Official API field extraction is not implemented in v1")
