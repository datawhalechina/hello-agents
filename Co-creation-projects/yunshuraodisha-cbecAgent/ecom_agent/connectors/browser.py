"""Browser-mode connector placeholder.

Real browser automation must be implemented only after verifying the user's
access mode, platform terms, login state, and rate limits. This placeholder
never bypasses access controls and never fabricates data.
"""

from __future__ import annotations

from typing import Any

from ecom_agent.connectors.base import InstagramConnector
from ecom_agent.models import AccessMode, Candidate


class BrowserInstagramConnector:
    access_mode = AccessMode.BROWSER

    def search_candidates(self, query: str, limit: int) -> list[Candidate]:
        raise NotImplementedError(
            "Browser connector requires a reviewed local-session implementation; "
            "use OfflineInstagramConnector for the course demo."
        )

    def extract_field(self, candidate: Candidate, field_name: str) -> Any:
        raise NotImplementedError("Browser field extraction is not implemented in v1")
