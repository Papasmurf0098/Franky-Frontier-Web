"""Source scheduling rules and read-only eligibility evidence for the dashboard."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, Iterable, Optional
from urllib.parse import urlsplit

from .timeutil import iso
from .timing_safety import aware_time, authority_timing, timing_issue

ERROR_RETRY_HOURS = 1
FAILED_STATUSES = {"error", "robots_blocked", "empty", "offline"}


def cadence_due_at(source: Dict, state: Dict, last: Optional[datetime] = None) -> Optional[datetime]:
    last = last if last is not None else aware_time(state.get("last_checked"))
    hours = ERROR_RETRY_HOURS if state.get("status") in FAILED_STATUSES else int(source.get("cadence_hours", 24))
    return last + timedelta(hours=hours) if last else None


def recorded_time(value) -> Optional[datetime]:
    return aware_time(value)


def authority_waits(rows: Iterable[Dict]) -> Dict[str, Optional[datetime]]:
    """A None boundary means a malformed persisted wait at this authority."""
    valid, invalid = authority_timing(rows)
    result: Dict[str, Optional[datetime]] = dict(valid)
    result.update({host: None for host in invalid})
    return result


def eligibility(source: Dict, state: Dict, waits: Optional[Dict[str, Optional[datetime]]] = None) -> Dict:
    """Earliest possible check from saved configuration/state, not an execution promise."""
    hours = int(source.get("cadence_hours", 24))
    result = {"cadence_hours": hours, "eligible_at": "", "reason": "first_check",
              "pause_until": "", "server_wait_until": ""}
    # The scanner and dashboard share the same fail-closed rule, including
    # malformed waits left by other or retired feeds on this authority.
    host = urlsplit(source["url"]).netloc.lower()
    if waits is not None and host in waits and waits[host] is None:
        return dict(result, reason="unknown", timing_issue="authority")
    if timing_issue(state, hours):
        return dict(result, reason="unknown", timing_issue="source")
    due = cadence_due_at(source, state)
    paused = recorded_time(state.get("circuit_open_until"))
    own_wait = recorded_time(state.get("retry_not_before"))
    shared_wait = (waits or {}).get(host)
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
