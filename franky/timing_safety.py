"""Fail closed for malformed persisted source timing, not for the entire run."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, Optional, Set, Tuple
from urllib.parse import urlsplit

from .timeutil import parse_ts

TIMING_FIELDS = {
    "retry_not_before": "server retry deadline",
    "circuit_open_until": "failure cooldown",
    "last_checked": "last check time",
}


def aware_time(value: object) -> Optional[datetime]:
    parsed = parse_ts(value) if isinstance(value, str) else None
    if parsed is None or parsed.tzinfo is None:
        return None
    try:
        return parsed.astimezone(timezone.utc)
    except (OverflowError, ValueError):
        return None


def invalid_time(value: object) -> bool:
    return value not in (None, "") and aware_time(value) is None


def timing_issue(state: Dict, cadence_hours: Optional[int] = None) -> str:
    invalid = next((label for key, label in TIMING_FIELDS.items() if invalid_time(state.get(key))), "")
    if invalid:
        return invalid
    last = aware_time(state.get("last_checked"))
    if last is not None and cadence_hours is not None:
        try:
            last + timedelta(hours=int(cadence_hours))
        except (TypeError, ValueError, OverflowError):
            return "last check time / cadence"
    return ""


def authority_timing(rows: Iterable[Dict]) -> Tuple[Dict[str, datetime], Set[str]]:
    """A malformed saved server wait blocks only its exact known authority."""
    waits: Dict[str, datetime] = {}
    invalid: Set[str] = set()
    for row in rows:
        try:
            host = urlsplit(row["url"]).netloc.lower()
        except (KeyError, TypeError, ValueError):
            continue
        if not host:
            continue
        value = row.get("retry_not_before")
        if invalid_time(value):
            invalid.add(host)
            continue
        until = aware_time(value)
        if until and (host not in waits or until > waits[host]):
            waits[host] = until
    return waits, invalid


def retry_boundaries(rows: Iterable[Dict], now: datetime) -> Tuple[Dict[str, datetime], Set[str]]:
    waits, invalid = authority_timing(rows)
    return {host: until for host, until in waits.items() if until > now}, invalid


def invalid_timing_note(skipped: Iterable[Dict]) -> str:
    count = sum(bool(row.get("timing_invalid")) for row in skipped)
    return (" %d source%s deferred by invalid saved timing; coverage incomplete." %
            (count, "" if count == 1 else "s")) if count else ""


def retry_deferral_note(skipped: Iterable[Dict]) -> str:
    count = sum(bool(row.get("retry_deferred")) for row in skipped)
    return (" %d source%s deferred by server Retry-After; coverage incomplete." %
            (count, "" if count == 1 else "s")) if count else ""
