"""Connector interfaces for Instagram data access."""

from __future__ import annotations

from typing import Any, Protocol

from ecom_agent.models import AccessMode, Candidate


class InstagramConnector(Protocol):
    """A source adapter used by the discovery pipeline."""

    access_mode: AccessMode

    def search_candidates(self, query: str, limit: int) -> list[Candidate]: ...

    def extract_field(self, candidate: Candidate, field_name: str) -> Any: ...
