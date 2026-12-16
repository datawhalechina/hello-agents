"""Deterministic normalization helpers.

These helpers never infer missing values.  They only canonicalize values that are
already present in a source file or connector response.
"""

from __future__ import annotations

import re
from typing import Any

_USERNAME_RE = re.compile(r"^[a-z0-9._]{1,30}$")


def normalize_username(value: str) -> str:
    """Return a canonical Instagram username without adding any information."""

    if not isinstance(value, str):
        raise TypeError("instagram username must be a string")
    normalized = value.strip()
    if normalized.startswith("@"):
        normalized = normalized[1:]
    normalized = normalized.lower()
    if not _USERNAME_RE.fullmatch(normalized):
        raise ValueError("invalid Instagram username")
    return normalized


def clean_text(value: Any) -> str | None:
    """Trim a source value and represent blank source values as missing."""

    if value is None:
        return None
    text = str(value).strip()
    return text or None


def parse_int(value: Any) -> int | None:
    """Parse an integer without rounding or inventing a value."""

    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError("boolean is not an integer metric")
    if isinstance(value, int):
        return value
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    return int(text)


def parse_float(value: Any) -> float | None:
    """Parse a finite floating-point metric without inventing a value."""

    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError("boolean is not a numeric metric")
    number = float(str(value).strip().replace(",", ""))
    if number != number or number in (float("inf"), float("-inf")):
        raise ValueError("metric must be finite")
    return number


def parse_bool(value: Any) -> bool | None:
    """Parse common explicit boolean representations; unknown stays missing."""

    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"true", "yes", "1"}:
        return True
    if text in {"false", "no", "0"}:
        return False
    return None


def enum_text(value: Any) -> str | None:
    """Return a stable lowercase token for an enum or source string."""

    if value is None:
        return None
    if hasattr(value, "value"):
        value = value.value
    text = str(value).strip()
    return text.lower() or None
