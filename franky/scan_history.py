"""Compact public evidence from saved scan attempts, independent of Radar memos."""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime
from typing import Dict, List, Optional

from .lm_studio_changelog import NAME as LM_CHANGELOG_NAME, BIONIC_NAME
from .timeutil import iso
from .timing_safety import aware_time

RECENT_SCAN_LIMIT = 50
ATTENTION_NAME_LIMIT = 12
RUN_ID = re.compile(r"(FF-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{6})(?:-([0-9]{1,5}))?")
STATUSES = {"completed", "completed_with_errors", "failed", "offline", "interrupted"}
TRIGGERS = {"schedule", "push", "workflow_dispatch", "manual"}
BUCKETS = ("read", "partial", "unchanged", "failed", "offline", "not_due", "paused", "server_wait", "invalid_timing", "unknown")
ATTENTION = ("partial", "failed", "offline", "paused", "server_wait", "invalid_timing", "unknown")
SOURCE_BUCKETS = {
    "ok": "read", "not_modified": "unchanged", "error": "failed",
    "robots_blocked": "failed", "empty": "failed", "offline": "offline",
    "circuit_open": "paused", "not_due": "not_due",
}


def run_id_order(value):
    """Validated UTC identifier and numeric suffix; never a claimed scan timestamp."""
    match = RUN_ID.fullmatch(value) if isinstance(value, str) else None
    if not match:
        return None
    base = match.group(1)
    try:
        # Fixed-width ASCII groups are already validated by the regex.
        datetime(int(base[3:7]), int(base[8:10]), int(base[11:13]),
                 int(base[14:16]), int(base[16:18]), int(base[18:20]))
    except ValueError:
        return None
    return base, int(match.group(2) or 0)


def valid_run_id(value) -> int:
    return int(run_id_order(value) is not None)


def safe_count(value) -> Optional[int]:
    # Number.isSafeInteger on the static client has the same bound.
    return value if type(value) is int and 0 <= value <= 2**53 - 1 else None


def partial_diagnostic(row: Dict) -> bool:
    """Recognize exact scanner-generated partial diagnostics on legacy reads."""
    detail, name = row.get("detail"), row.get("name")
    if row.get("status") != "ok" or not isinstance(detail, str):
        return False
    if re.search(r"(?:^|; )[1-9][0-9]* article pages failed \(", detail):
        return True
    return bool(name in (LM_CHANGELOG_NAME, BIONIC_NAME) and re.search(
        r"(?:^|; )[1-9][0-9]* invalid or ambiguous " + re.escape(name) + r" cards omitted(?:; |$)", detail))


def source_outcomes(raw) -> Optional[List[Dict]]:
    """Validate one saved outcome list. URLs stay internal for identity checks."""
    if not isinstance(raw, str):
        return None
    try:
        rows = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if not isinstance(rows, list):
        return None
    seen = set()
    result = []
    for row in rows:
        if not isinstance(row, dict):
            return None
        name, status = row.get("name"), row.get("status")
        if (not isinstance(name, str) or not name or name != name.strip() or len(name) > 160
                or any(ord(ch) < 32 or ord(ch) == 127 for ch in name)
                or name.casefold() in seen or not isinstance(status, str) or not status):
            return None
        seen.add(name.casefold())
        bucket = SOURCE_BUCKETS.get(status, "unknown")
        invalid, retry = row.get("timing_invalid", False), row.get("retry_deferred", False)
        partial = row.get("coverage_partial", False)
        if "coverage_partial" not in row and partial_diagnostic(row):
            partial = True
        if (type(partial) is not bool or (partial and status != "ok") or
                type(invalid) is not bool or type(retry) is not bool or (invalid and retry)
                or ((invalid or retry) and status != "not_due")):
            bucket = "unknown"
        elif partial:
            bucket = "partial"
        elif status == "not_due":
            if invalid:
                bucket = "invalid_timing"
            elif retry:
                bucket = "server_wait"
        result.append({"name": name, "bucket": bucket, "url": row.get("url"),
                       "seen": safe_count(row.get("seen")), "emitted": safe_count(row.get("emitted"))})
    return result


def coverage_evidence(raw) -> tuple:
    """Exclusive buckets and bounded affected names, no raw diagnostics/URLs."""
    rows = source_outcomes(raw)
    if rows is None:
        return None, {}
    counts = dict.fromkeys(BUCKETS, 0)
    names: Dict[str, List[str]] = {}
    for row in rows:
        name, bucket = row["name"], row["bucket"]
        counts[bucket] += 1
        if bucket in ATTENTION and len(names.setdefault(bucket, [])) < ATTENTION_NAME_LIMIT:
            names[bucket].append(name)
    return {"total": len(rows), **counts}, names


def summarize_source_history(rows: List[Dict], configs: List[Dict]) -> Dict[str, Dict]:
    """Qualify recent per-source outcomes by exact URL versus older name-only records."""
    active = [source for source in configs if source.get("enabled", True) and isinstance(source.get("name"), str)
              and source["name"] and isinstance(source.get("url"), str) and source["url"]]
    name_counts = Counter(source["name"].casefold() for source in active)
    url_counts = Counter(source["url"] for source in active)
    by_name = {source["name"]: source["url"] for source in active
               if name_counts[source["name"].casefold()] == 1 and url_counts[source["url"]] == 1}
    stats = {url: {"attempts": 0, "exact": dict.fromkeys(BUCKETS, 0), "name_only": dict.fromkeys(BUCKETS, 0),
                  "other_url": 0, "not_listed": 0, "missing_coverage": 0,
                  "candidate_metrics": {}} for url in by_name.values()}
    attempts = missing = 0
    for row in rows:
        run_id = row.get("run_id")
        if not valid_run_id(run_id):
            continue
        attempts += 1
        outcomes = source_outcomes(row.get("sources_json"))
        if outcomes is None:
            missing += 1
            continue
        for outcome in outcomes:
            url = by_name.get(outcome["name"])
            if not url:
                continue
            recorded = outcome["url"]
            group = "exact" if recorded == url else "name_only" if recorded in (None, "") else ""
            if group:
                stats[url][group][outcome["bucket"]] += 1
                if outcome["bucket"] == "read":
                    # These are source collector counts, before global scoring,
                    # retention and de-duplication, with different per-source caps.
                    metric = stats[url]["candidate_metrics"].setdefault(group,
                        {"checks": 0, "missing": 0, "seen": 0, "candidates": 0, "zero": 0})
                    seen, candidates = outcome["seen"], outcome["emitted"]
                    if (seen is None or candidates is None or candidates > seen
                            or safe_count(metric["seen"] + seen) is None
                            or safe_count(metric["candidates"] + candidates) is None):
                        metric["missing"] += 1
                    else:
                        metric["checks"] += 1
                        metric["seen"] += seen
                        metric["candidates"] += candidates
                        metric["zero"] += int(candidates == 0)
            else:
                # A historical name can outlive a changed feed URL. Do not
                # transfer that result to the currently configured source.
                stats[url]["other_url"] += 1
    for result in stats.values():
        result["attempts"] = attempts
        result["missing_coverage"] = missing
        if not result["candidate_metrics"]:
            result.pop("candidate_metrics")
        result["not_listed"] = attempts - missing - result["other_url"] - sum(result["exact"].values()) - sum(result["name_only"].values())
    return stats


def observed_time(value, as_of: datetime) -> Optional[datetime]:
    parsed = aware_time(value)
    return parsed if parsed is not None and as_of.tzinfo is not None and parsed <= as_of else None


def summarize_history(rows: List[Dict], wire: List[Dict], findings: List[Dict], as_of: datetime) -> List[Dict]:
    wire_counts = Counter(row.get("run_id") for row in wire)
    radar_counts = Counter(row.get("run_id") for row in findings)
    result = []
    for row in rows:
        run_id = row["run_id"]
        if not valid_run_id(run_id):
            continue
        status = row["status"] if row["status"] in STATUSES else "unknown"
        trigger = row["trigger"] if row["trigger"] in TRIGGERS else "unknown"
        started = observed_time(row["started_at"], as_of)
        finished = observed_time(row["finished_at"], as_of)
        if not started or (finished and finished < started):
            finished = None
        coverage, attention = coverage_evidence(row["sources_json"])
        # Failed/interrupted attempts lacking a saved result may just retain
        # zero defaults from INSERT; don't present those as measured output.
        output_known = coverage is not None or status in {"completed", "completed_with_errors"}
        def output(key):
            return safe_count(row[key]) if output_known else None
        report = "reports/" + run_id + ".md" if row["report_name"] == run_id + ".md" else ""
        result.append({
            "run_id": run_id, "trigger": trigger, "status": status,
            "started_at": iso(started) if started else None,
            "finished_at": iso(finished) if finished else None,
            "duration_seconds": int((finished - started).total_seconds()) if started and finished else None,
            "new_wire": output("num_headlines"), "new_radar": output("num_findings"),
            "updated_radar": output("num_updated"), "watch": output("num_watchlist_items"),
            "retained_wire": wire_counts[run_id], "retained_radar": radar_counts[run_id],
            "coverage": coverage, "attention": attention, "report": report,
        })
    return result
