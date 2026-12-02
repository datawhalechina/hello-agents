"""Format-only email validation and suppression helpers.

A valid format is not evidence that a mailbox exists or that a message can be
delivered.  No network lookup, SMTP connection, or sender invocation occurs in
this module.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from ecom_agent.models import EmailFormatStatus

_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def validate_email_format(email: str | None) -> EmailFormatStatus:
    """Check only the shape of an email address.

    Deliberately does not check DNS, mailbox existence, role-account policy, or
    deliverability.  Empty and unextractable values remain distinct statuses.
    """

    if email is None:
        return EmailFormatStatus.EMPTY
    value = email.strip()
    if not value:
        return EmailFormatStatus.EMPTY
    if len(value) > 254 or not _EMAIL_RE.fullmatch(value):
        return EmailFormatStatus.INVALID_FORMAT
    return EmailFormatStatus.VALID_FORMAT


def is_valid_email_format(email: str | None) -> bool:
    """Convenience predicate for the format-only validator."""

    return validate_email_format(email) is EmailFormatStatus.VALID_FORMAT


def normalized_email(email: str | None) -> str | None:
    """Normalize an address for exact suppression matching only."""

    if email is None:
        return None
    value = email.strip()
    return value or None


def load_suppression_list(path: str | Path | None) -> set[str]:
    """Load a CSV suppression list without contacting any recipient."""

    if path is None:
        return set()
    suppression_path = Path(path)
    if not suppression_path.exists():
        return set()
    suppressed: set[str] = set()
    with suppression_path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            value = normalized_email(row.get("email"))
            if value:
                suppressed.add(value.casefold())
    return suppressed


def is_suppressed(email: str | None, suppression_list: set[str]) -> bool:
    """Return whether an address is present in the supplied suppression list."""

    value = normalized_email(email)
    return bool(value and value.casefold() in suppression_list)
