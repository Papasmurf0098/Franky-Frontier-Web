"""Structured metadata from already-fetched public Hub listings.

This is a separate observation, never a new release, a verified license, or
evidence of current download permission. No model-card requests are made.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Dict, Iterable, Optional

from .timeutil import iso, parse_ts

HUB_ADAPTERS = {
    "Hugging Face: Trending models": "hugging_face_models",
    "Hugging Face: Trending GGUF": "hugging_face_models",
    "Hugging Face: Trending MLX": "hugging_face_mlx_models",
}
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
PART = re.compile(r"[A-Za-z0-9_](?:[A-Za-z0-9._-]{0,94}[A-Za-z0-9_])?")
GATES = {"", "manual", "auto", "required", "not_gated"}
FIELDS = {"license", "license_conflict", "gate", "task", "library"}
PREFIX = "https://huggingface.co/"


def is_hub_source(source: Dict) -> bool:
    name = source.get("name")
    return isinstance(name, str) and name in HUB_ADAPTERS and source.get("adapter") == HUB_ADAPTERS[name]


def hub_id(value: object) -> str:
    if not isinstance(value, str):
        return ""
    parts = value.split("/")
    if (len(parts) != 2 or value.lower().endswith(".git") or "--" in value or ".." in value
            or any(not PART.fullmatch(part) for part in parts)):
        return ""
    return value


def exact_model_url(value: object) -> bool:
    return isinstance(value, str) and value.startswith(PREFIX) and bool(hub_id(value[len(PREFIX):]))


def token(value: object) -> str:
    return value if isinstance(value, str) and TOKEN.fullmatch(value) else ""


def metadata(model: Dict) -> Dict:
    tags = model.get("tags")
    licenses = {tag.split(":", 1)[1] for tag in tags
                if isinstance(tag, str) and tag.startswith("license:")} if isinstance(tags, list) else set()
    gated = model.get("gated")
    gate = ("manual" if gated == "manual" else "auto" if gated == "auto" else
            "required" if gated is True else "not_gated" if gated is False else "")
    return {"license": token(next(iter(licenses))) if len(licenses) == 1 else "",
            "license_conflict": len(licenses) > 1, "gate": gate,
            "task": token(model.get("pipeline_tag")), "library": token(model.get("library_name"))}


def catalog_candidates(source: Dict, data: object, entries: Iterable[Dict]) -> Dict[str, Dict]:
    if not is_hub_source(source) or not isinstance(data, list):
        return {}
    # The existing adapter and topic filters decide what is eligible evidence.
    # The already-returned listing may be longer than the news cap: only
    # retained same-owner records can later receive observations beyond it.
    accepted = {entry.get("link") for entry in entries if exact_model_url(entry.get("link"))}
    found: Dict[str, Dict] = {}
    ambiguous = set()
    for raw in data:
        if not isinstance(raw, dict):
            continue
        primary, alias = raw.get("id"), raw.get("modelId")
        if primary not in (None, "") and alias not in (None, "") and primary != alias:
            continue
        ident = hub_id(primary if primary not in (None, "") else alias)
        if not ident:
            continue
        url = PREFIX + ident
        if url not in accepted:
            continue
        if raw.get("private") is True or raw.get("disabled") is True:
            ambiguous.add(url)
            continue
        value = metadata(raw)
        if url in found and found[url] != value:
            ambiguous.add(url)
        found[url] = value
    return {url: value for url, value in found.items() if url not in ambiguous}


def metadata_only(store, source: Dict, seen: Optional[Dict], url: str) -> bool:
    # A Hub listing's generated summary is just catalog evidence; even a
    # license change is not a content edit to an already-processed model.
    if not is_hub_source(source) or not exact_model_url(url) or not seen or seen["source_url"] != source["url"]:
        return False
    if seen["outcome"] == "stale":
        # A discarded item may have its source date corrected. A retained
        # listing, however, is not a new release because a tag changed.
        with store.reader() as conn:
            visible = conn.execute("SELECT EXISTS(SELECT 1 FROM headlines WHERE url=? UNION ALL "
                                   "SELECT 1 FROM findings WHERE source_url=? UNION ALL "
                                   "SELECT 1 FROM watchlist WHERE source_url=?)", (url, url, url)).fetchone()[0]
        if not visible:
            return False
    if seen["outcome"] == "wire" and not source.get("wire_only"):
        # Preserve the independent Wire-to-Radar promotion path.
        with store.reader() as conn:
            has_radar = conn.execute("SELECT EXISTS(SELECT 1 FROM findings WHERE source_url=? UNION ALL "
                                     "SELECT 1 FROM watchlist WHERE source_url=?)", (url, url)).fetchone()[0]
        if not has_radar:
            return False
    return True


def save_observations(conn, result: Dict, now: datetime) -> None:
    source = result["source"]
    if result["status"] != "ok" or not is_hub_source(source):
        return
    for url, value in result.get("catalog_candidates", {}).items():
        conn.execute("""
            INSERT INTO catalog_observations(url,source_url,source_name,observed_at,metadata)
            SELECT ?,?,?,?,?
            WHERE EXISTS(SELECT 1 FROM seen_items WHERE url=? AND source_url=?)
              AND (EXISTS(SELECT 1 FROM headlines WHERE url=? AND source_name=?)
                   OR EXISTS(SELECT 1 FROM findings WHERE source_url=? AND source_name=?))
            ON CONFLICT(url) DO UPDATE SET source_url=excluded.source_url,
              source_name=excluded.source_name, observed_at=excluded.observed_at,
              metadata=excluded.metadata
            WHERE excluded.observed_at > catalog_observations.observed_at
        """, (url, source["url"], source["name"], iso(now), json.dumps(value, separators=(",", ":"), sort_keys=True),
              url, source["url"], url, source["name"], url, source["name"]))


def prune_observations(conn) -> None:
    conn.execute("""
        DELETE FROM catalog_observations
        WHERE NOT EXISTS(SELECT 1 FROM seen_items s
                         WHERE s.url=catalog_observations.url AND s.source_url=catalog_observations.source_url)
           OR (NOT EXISTS(SELECT 1 FROM headlines h
                          WHERE h.url=catalog_observations.url AND h.source_name=catalog_observations.source_name)
               AND NOT EXISTS(SELECT 1 FROM findings f
                              WHERE f.source_url=catalog_observations.url AND f.source_name=catalog_observations.source_name))
    """)


def recorded_utc(value: object) -> Optional[datetime]:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value):
        return None
    parsed = parse_ts(value)
    return parsed if parsed and parsed.tzinfo is not None and iso(parsed) == value else None


def published_observation(row: Dict, observation: Optional[Dict], owners: Dict, as_of: datetime) -> Optional[Dict]:
    if (not observation or not exact_model_url(row.get("url") or row.get("source_url"))
            or row.get("source_name") != observation["source_name"]
            or owners.get(row.get("source_name")) != {observation["source_url"]}):
        return None
    observed = recorded_utc(observation["observed_at"])
    captured = recorded_utc(row.get("captured_at"))
    if not observed or not captured or as_of.tzinfo is None or not captured <= observed <= as_of:
        return None
    try:
        value = json.loads(observation["metadata"])
    except (TypeError, ValueError):
        return None
    if not isinstance(value, dict) or set(value) != FIELDS or type(value["license_conflict"]) is not bool:
        return None
    if any(not isinstance(value[key], str) or (value[key] and token(value[key]) != value[key])
           for key in ("license", "task", "library")):
        return None
    if (not isinstance(value["gate"], str) or value["gate"] not in GATES
            or (value["license_conflict"] and value["license"])):
        return None
    return dict(value, observed_at=observation["observed_at"])
