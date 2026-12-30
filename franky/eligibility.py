"""Source scheduling rules and read-only eligibility evidence for the dashboard."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, Iterable, Optional
from urllib.parse import urlsplit

from .timeutil import iso, parse_ts

ERROR_RETRY_HOURS = 1
FAILED_STATUSES = {"error", "robots_blocked", "empty", "offline"}


def cadence_due_at(source: Dict, state: Dict, last: Optional[datetime] = None) -> Optional[datetime]:
    last = last if last is not None else parse_ts(state.get("last_checked"))
    hours = ERROR_RETRY_HOURS if state.get("status") in FAILED_STATUSES else int(source.get("cadence_hours", 24))
    return last + timedelta(hours=hours) if last else None


def recorded_time(value) -> Optional[datetime]:
    parsed = parse_ts(value) if isinstance(value, str) else None
    return parsed if parsed and parsed.tzinfo is not None else None


def authority_waits(rows: Iterable[Dict]) -> Dict[str, datetime]:
    """Include retired feeds: a recorded server boundary may apply to a current sibling."""
    waits: Dict[str, datetime] = {}
    for row in rows:
        until = recorded_time(row.get("retry_not_before"))
        if until:
            try:
                host = urlsplit(row["url"]).netloc.lower()
            except (KeyError, TypeError, ValueError):
                continue
            if host and (host not in waits or until > waits[host]):
                waits[host] = until
    return waits


def eligibility(source: Dict, state: Dict, waits: Optional[Dict[str, datetime]] = None) -> Dict:
    """Earliest possible check from saved configuration/state, not an execution promise."""
    hours = int(source.get("cadence_hours", 24))
    result = {"cadence_hours": hours, "eligible_at": "", "reason": "first_check",
              "pause_until": "", "server_wait_until": ""}
    # Never turn malformed saved timing into a reassuring eligibility estimate.
    for key in ("last_checked", "circuit_open_until", "retry_not_before"):
        if state.get(key) and not recorded_time(state[key]):
            return dict(result, reason="unknown")
    due = cadence_due_at(source, state)
    paused = recorded_time(state.get("circuit_open_until"))
    own_wait = recorded_time(state.get("retry_not_before"))
    shared_wait = (waits or {}).get(urlsplit(source["url"]).netloc.lower())
    server = max((x for x in (own_wait, shared_wait) if x is not None), default=None)
    # Tie-breaking favors the server boundary, then a circuit breaker, then cadence.
    limits = [(due, "retry" if state.get("status") in FAILED_STATUSES else "cadence"),
              (paused, "cooldown"), (server, "server_wait")]
    active = [(moment, index, reason) for index, (moment, reason) in enumerate(limits) if moment]
    if active:
        moment, _, reason = max(active)
        result.update(eligible_at=iso(moment), reason=reason)
    result.update(pause_until=iso(paused) if paused else "", server_wait_until=iso(server) if server else "")
    return result
