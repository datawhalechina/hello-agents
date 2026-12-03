"""Offline synthetic Instagram connector for demos and tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ecom_agent.connectors.base import InstagramConnector
from ecom_agent.files import FileManager
from ecom_agent.models import AccessMode, Candidate
from ecom_agent.tools.normalization import normalize_username


class OfflineInstagramConnector:
    """Read synthetic candidates/profiles from CSV files."""

    def __init__(
        self,
        data_dir: str | Path = "data",
        access_mode: AccessMode = AccessMode.BROWSER,
        fail_once_fields: set[str] | None = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.access_mode = access_mode
        self.fail_once_fields = set(fail_once_fields or set())
        self._failed: set[str] = set()
        self.files = FileManager()
        self._candidates = self.files.read_csv(self.data_dir / "sample_candidates.csv")
        self._profiles = {
            normalize_username(str(row["instagram_username"])): row
            for row in self.files.read_csv(self.data_dir / "sample_profiles.csv")
        }

    def search_candidates(self, query: str, limit: int) -> list[Candidate]:
        candidates: list[Candidate] = []
        query_text = query.strip().casefold()
        for row in self._candidates:
            username = normalize_username(str(row["instagram_username"]))
            if query_text and query_text not in username.casefold():
                continue
            candidates.append(
                Candidate(
                    instagram_username=username,
                    source_url=str(row["source_url"]),
                    source_type=self.access_mode,
                )
            )
            if len(candidates) >= limit:
                break
        return candidates

    def extract_field(self, candidate: Candidate, field_name: str) -> Any:
        key = f"{candidate.instagram_username}:{field_name}"
        if field_name in self.fail_once_fields and key not in self._failed:
            self._failed.add(key)
            raise RuntimeError(f"synthetic transient failure for {field_name}")
        row = self._profiles.get(candidate.instagram_username)
        if row is None:
            return None
        return row.get(field_name)
