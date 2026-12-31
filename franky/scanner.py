"""The scan pipeline: collect, score, merge, store. It runs inside GitHub Actions.

Everything fresh that a source reports goes on the news wire (the headlines table). The radar
(findings and the watchlist) is the scored subset, and sources marked wire_only skip it.

Each source fails on its own. One broken site never stops the others, and a failing site
is reported in source health rather than hidden. A re-scan is idempotent: an item is
identified by its URL and changes only when its content fingerprint changes.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlsplit

from . import scoring
from .adapters import ADAPTERS, AdapterError
from .catalog import catalog_candidates, is_hub_source, metadata_only, prune_observations, save_observations
from .eligibility import ERROR_RETRY_HOURS, FAILED_STATUSES, cadence_due_at
from .fetcher import FetchError, Fetcher, RobotsBlocked, host_in_domain, site_domain
from .lm_studio_changelog import (LISTING as LM_CHANGELOG_URL, NAME as LM_CHANGELOG_NAME,
                                  BIONIC_LISTING, BIONIC_NAME, parse_changelog, parse_bionic_changelog)
from .parsing import FeedError, canonical_url, external_url, key_sentences, looks_like_feed, parse_feed, parse_page, web_url_parts
from .report import memo_takeaway, render_report
from .scoring import assess, freshness_evidence, has_any, similarity
from .store import Store
from .timeutil import iso, now_utc, parse_ts
from .timing_safety import aware_time, invalid_time, invalid_timing_note, retry_boundaries, retry_deferral_note, timing_issue

CHANGELOG_SOURCES = {"lm_studio_changelog": (LM_CHANGELOG_URL, LM_CHANGELOG_NAME, parse_changelog),
                     "bionic_changelog": (BIONIC_LISTING, BIONIC_NAME, parse_bionic_changelog)}

# Public registry feeds are package-listing events, not model releases or
# compatibility evidence. Admit only exact, separately researched project routes.
PYPI_PROJECTS = {"mlx": ("MLX PyPI packages", "MLX"),
                 "sherpa-onnx": ("sherpa-onnx PyPI packages", "sherpa-onnx")}
PYPI_VERSION = re.compile(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}")

CLUSTER_THRESHOLD = 0.55
CIRCUIT_FAILURE_LIMIT = 3
CIRCUIT_COOLDOWN = timedelta(hours=24)
SHORT_SUMMARY_CHARS = 80
SUMMARY_LIMIT = 420
TITLE_LIMIT = 240
# After this many article failures in a row, the site is struggling, so stop for this scan.
ARTICLE_FAILURE_LIMIT = 3
VALID_TIERS = {"Tier 1", "Tier 2", "Tier 3"}
PRIORITY_RANK = {"High": 0, "Medium": 1, "Low": 2}
FEED_READ_LIMIT = 50
URL_DATE_TOKEN = re.compile(r"\{(epoch|date)_days_ago:(\d+)\}")
# API sources must work with no account. A key in the config would also end up in a public repo.
CREDENTIAL_IN_URL = re.compile(r"(api_?key|access_?token|client_secret|auth|password|token)=", re.I)
# The sections of the news hub. Every source files its headlines under one of these.
DESKS = ("Labs", "Industry", "Research", "Builders", "Community", "Releases")
DEFAULT_DESK = "Industry"
WIRE_SUMMARY_LIMIT = 220
# The wire is news, not an archive. Older headlines are dropped so the history stays small.
WIRE_KEEP_DAYS = 30


class ConfigError(ValueError):
    pass


class ScanInProgress(RuntimeError):
    pass


def load_sources(path: Path) -> List[Dict]:
    try:
        config = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError("could not read %s: %s" % (path, exc)) from exc
    sources = config.get("sources") if isinstance(config, dict) else None
    if not isinstance(sources, list) or not sources:
        raise ConfigError("%s has no sources" % path)
    seen = set()
    visible_names = set()
    for source in sources:
        if not isinstance(source, dict):
            raise ConfigError("%s has a source that isn't an object: %r" % (path, source))
        name = source.get("name") or "(unnamed)"
        for key in ("name", "company", "url", "kind", "category", "trust_tier"):
            if not source.get(key):
                raise ConfigError("source %s is missing %s" % (name, key))
        try:
            web_url_parts(source["url"])
            if source["url"] != source["url"].strip():
                raise ValueError("source URL has surrounding whitespace")
        except ValueError:
            raise ConfigError("source %s needs a valid credential-free web address" % name) from None
        if CREDENTIAL_IN_URL.search(source["url"]) or source.get("headers"):
            raise ConfigError("source %s looks like it uses a credential. Sources must not need an account" % name)
        if source["url"] in seen:
            raise ConfigError("duplicate source URL for %s" % name)
        seen.add(source["url"])
        # Headline ownership and dashboard facets use the configured visible name.
        # Two URLs must not share indistinguishable publisher identities.
        if not isinstance(source["name"], str) or not source["name"].strip() or source["name"] != source["name"].strip():
            raise ConfigError("source name must be a nonempty string without surrounding whitespace")
        name_key = source["name"].casefold()
        if name_key in visible_names:
            raise ConfigError("duplicate source name for %s" % name)
        visible_names.add(name_key)
        for key, default in (("cadence_hours", 24), ("max_items", 8)):
            value = source.get(key, default)
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ConfigError("source %s needs %s to be a whole number above 0" % (name, key))
        if source["kind"] not in ("feed", "page", "api", *CHANGELOG_SOURCES):
            raise ConfigError("source %s has unknown kind %s" % (name, source["kind"]))
        if source["kind"] in CHANGELOG_SOURCES and (
                (source["url"], name) != CHANGELOG_SOURCES[source["kind"]][:2] or
                source.get("wire_only") is not True or source.get("read_articles") is not False or
                source.get("max_items", 8) > 3 or source.get("cadence_hours", 24) < 24):
            raise ConfigError("Stable changelog requires the exact official URL/name, Wire-only, no article reads, daily cadence and at most three versions")
        if source["kind"] == "api" and source.get("adapter") not in ADAPTERS:
            raise ConfigError("source %s needs an adapter, one of: %s" % (name, ", ".join(sorted(ADAPTERS))))
        for key in ("require_keywords", "exclude_keywords"):
            value = source.get(key, [])
            if not isinstance(value, list) or not all(isinstance(term, str) for term in value):
                raise ConfigError("source %s needs %s to be a list of words" % (name, key))
        if source.get("desk", DEFAULT_DESK) not in DESKS:
            raise ConfigError("source %s has unknown desk %s. Use one of: %s" % (name, source.get("desk"), ", ".join(DESKS)))
        if not isinstance(source.get("wire_only", False), bool):
            raise ConfigError("source %s needs wire_only to be true or false" % name)
        if source["trust_tier"] not in VALID_TIERS:
            raise ConfigError("source %s has unknown trust tier %s" % (name, source["trust_tier"]))
        if source["kind"] == "page" and not source.get("article_path"):
            raise ConfigError("page source %s needs article_path" % name)
        if "recover_recent_feed_gaps" in source and (source["kind"] != "feed" or
                not isinstance(source["recover_recent_feed_gaps"], bool)):
            raise ConfigError("source %s needs recover_recent_feed_gaps to be boolean and feed-only" % name)
        if ("pypi_project" in source or name in {row[0] for row in PYPI_PROJECTS.values()}
                or source["url"] in {"https://pypi.org/rss/project/%s/releases.xml" % project for project in PYPI_PROJECTS}):
            project = source.get("pypi_project")
            if (not isinstance(project, str) or project not in PYPI_PROJECTS
                    or name != PYPI_PROJECTS[project][0]
                    or source["url"] != "https://pypi.org/rss/project/%s/releases.xml" % project
                    or source["kind"] != "feed" or source.get("wire_only") is not True
                    or source.get("read_articles") is not False or source.get("max_items", 8) > 3
                    or source.get("cadence_hours", 24) < 24 or source.get("recover_recent_feed_gaps")):
                raise ConfigError("PyPI package feeds require a reviewed project route, Wire-only, no article reads, daily cadence and at most three versions")
        feed_link_pattern = source.get("feed_link_pattern")
        if feed_link_pattern is not None:
            if source["kind"] != "feed" or not isinstance(feed_link_pattern, str) or not feed_link_pattern or len(feed_link_pattern)>512:
                raise ConfigError("source %s needs a bounded feed_link_pattern only for a feed" % name)
            try:
                re.compile(feed_link_pattern)
            except re.error as exc:
                raise ConfigError("source %s has a bad feed_link_pattern: %s" % (name, exc)) from exc
        for key in ("article_path", "article_path_exclude", "exclude_title_pattern"):
            try:
                re.compile(source.get(key) or "")
            except re.error as exc:
                raise ConfigError("source %s has a bad %s: %s" % (name, key, exc)) from exc
    return sources


def load_tools(path: Path) -> List[Dict]:
    try:
        config = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError("could not read %s: %s" % (path, exc)) from exc
    tools = config.get("tools", []) if isinstance(config, dict) else None
    if not isinstance(tools, list):
        raise ConfigError("%s needs a list of tools" % path)
    for tool in tools:
        if not isinstance(tool, dict) or not tool.get("tool_id") or not tool.get("tool_name"):
            raise ConfigError("%s has a tool without tool_id and tool_name: %r" % (path, tool))
    return tools


def fingerprint(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:24]


def stable_id(prefix: str, url: str) -> str:
    return "%s-%s" % (prefix, hashlib.sha256(url.encode("utf-8")).hexdigest()[:12])


def _shorten(text: str, limit: int = SUMMARY_LIMIT) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def source_due(source: Dict, state: Dict, now: datetime) -> Tuple[bool, str]:
    issue = timing_issue(state, source.get("cadence_hours", 24))
    if issue:
        return False, "Invalid saved timing (%s); source not checked" % issue
    retry_at = aware_time(state.get("retry_not_before"))
    if retry_at and retry_at > now:
        return False, "Server Retry-After until %s" % iso(retry_at)
    last_checked = parse_ts(state.get("last_checked"))
    if not last_checked:
        return True, "first check"
    due_at = cadence_due_at(source, state, last_checked)
    if now >= due_at:
        return True, "due"
    return False, "next check %s" % iso(due_at)


def circuit_open(state: Dict, now: datetime) -> bool:
    value = state.get("circuit_open_until")
    until = aware_time(value)
    return invalid_time(value) or bool(until and until > now)


def _description(info: Dict, source: Dict, listing_description: str = "") -> str:
    """The page's own summary, unless it is the site's stock text on every page."""
    description = str(info.get("description") or "")
    stock = source.get("boilerplate_description")
    is_stock = description == listing_description or bool(stock and re.search(stock, description))
    if description and not is_stock:
        return description
    sentences = key_sentences(str(info.get("text") or ""), limit=3)
    return " ".join([s for s in sentences if s != info.get("title")][:2])


def expand_url(url: str, now: datetime) -> str:
    """Fill in rolling time windows, such as {epoch_days_ago:7} or {date_days_ago:30}."""

    def replace(match) -> str:
        moment = now - timedelta(days=int(match.group(2)))
        return str(int(moment.timestamp())) if match.group(1) == "epoch" else moment.strftime("%Y-%m-%d")

    return URL_DATE_TOKEN.sub(replace, url)


def _without_excluded_titles(entries: List[Dict], source: Dict) -> List[Dict]:
    pattern = source.get("exclude_title_pattern")
    return [entry for entry in entries if not re.search(pattern, entry["title"])] if pattern else entries


def _pypi_package_entries(entries: List[Dict], project: str) -> List[Dict]:
    """Exact numeric triplet and project/version URL; no inferred package state."""
    kept = []
    label = PYPI_PROJECTS[project][1]
    for entry in entries:
        version = entry["title"]
        expected = "https://pypi.org/project/%s/%s/" % (project, version)
        if not PYPI_VERSION.fullmatch(version) or entry["link"] != expected:
            continue
        kept.append(dict(entry, title="%s package release %s" % (label, version),
                         summary="PyPI package listing. Review the release page, required platform, Python and model compatibility, and any yanked status before installing."))
    return kept


def _with_feed_links(entries: List[Dict], source: Dict) -> List[Dict]:
    """Optional precise canonical-link constraint before the bounded source cap."""
    pattern = source.get("feed_link_pattern")
    if not pattern:
        return entries
    kept = []
    for entry in entries:
        try:
            url = canonical_url(entry["link"])
        except ValueError:
            continue
        if re.fullmatch(pattern, url):
            kept.append(entry)
    return kept


def _on_topic(entries: List[Dict], source: Dict) -> List[Dict]:
    """Apply a source's require_keywords and exclude_keywords. General feeds need this to stay on AI."""
    required = source.get("require_keywords") or []
    excluded = source.get("exclude_keywords") or []
    if not required and not excluded:
        return entries
    kept = []
    for entry in entries:
        haystack = ("%s %s" % (entry["title"], entry["summary"])).lower()
        if required and not has_any(haystack, required):
            continue
        if has_any(haystack, excluded):
            continue
        kept.append(entry)
    return kept


def _wire_promotion(store: Store, source: Dict, url: str, seen: Optional[Dict]) -> bool:
    # A Wire-only report does not exhaust a URL's Radar eligibility. Only a
    # configured Radar source independently reporting it may claim that lane.
    # Older overlapping scans occasionally recorded "wire" for an already
    # stored finding; never let such a row displace the existing Radar record.
    return bool(seen and seen["outcome"] == "wire" and not source.get("wire_only")
                and not store.has_radar_record(url))


def _stale_date_recovery(
    store: Store, source: Dict, url: str, seen: Optional[Dict], mark: str,
    published: str, today: Optional[date],
) -> bool:
    """Reconsider a discarded URL only on its owner's explicit corrected date.

    The content fingerprint intentionally excludes dates and attention counts.
    A fresh, known source event can correct the original stale decision; an
    unknown/modification-only/far-future date or other publisher cannot.
    """
    if (not seen or seen["outcome"] != "stale" or seen["source_url"] != source["url"]
            or seen["fingerprint"] != mark or today is None or not published):
        return False
    try:
        dated = date.fromisoformat(published)
    except (TypeError, ValueError):
        return False
    if not today - timedelta(days=scoring.MAX_FRESHNESS_DAYS) <= dated <= today + timedelta(days=1):
        return False
    # Do not revise an existing visible record just because a subsequent
    # observation marked its seen ledger stale.
    return not store.has_visible_record(url)


def _collect_api(source: Dict, text: str, store: Store, today: Optional[date] = None) -> Dict:
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise AdapterError("response is not valid JSON: %s" % exc) from exc
    entries = _without_excluded_titles(ADAPTERS[source["adapter"]](data), source)
    # The cap is on unique, valid, non-stale candidates in the source's own
    # rank order, before checking history. Known old dates must not displace
    # a fresh result lower in the API response; keep old candidates for the
    # ordinary stale decision/ledger, without spending a fresh candidate slot.
    # Unknown dates remain eligible. Do not skip seen rows before counting slots.
    kept = []
    unique_urls = set()
    invalid_links = 0
    eligible = 0
    old_dated = 0
    cutoff = (today - timedelta(days=scoring.MAX_FRESHNESS_DAYS)).isoformat() if today is not None else ""
    limit = int(source.get("max_items", 8))
    for entry in _on_topic(entries, source):
        try:
            url = external_url(entry["link"])
        except ValueError:
            # Never retain or fetch a non-web, malformed or credentialed link.
            invalid_links += 1
            continue
        if url in unique_urls:
            continue
        unique_urls.add(url)
        kept.append((entry, url))
        # Adapter dates are normalized ISO days or empty, matching the scoring
        # age gate's inclusive 60-day cutoff. No relevance score is needed.
        published = entry.get("published") or ""
        if cutoff and published and published < cutoff:
            old_dated += 1
            continue
        eligible += 1
        if eligible >= limit:
            break

    items: List[Dict] = []
    for entry, url in kept:
        # Attention isn't in the fingerprint, or every new upvote would count as an edit.
        mark = fingerprint(entry["title"], entry["summary"])
        seen = store.seen_item(url)
        promote_wire = _wire_promotion(store, source, url, seen)
        recover_stale = _stale_date_recovery(store, source, url, seen, mark, entry["published"], today)
        if seen and not promote_wire and not recover_stale and (seen["fingerprint"] == mark or seen["source_url"] != source["url"]):
            # Another source already owns the Radar decision; a repost cannot replace it.
            continue
        items.append(
            {
                "title": entry["title"],
                "description": entry["summary"],
                "text": "",
                "url": url,
                "published": entry["published"],
                "published_at": entry.get("published_at", ""),
                "published_source": "api" if entry["published"] else "unknown",
                "status": "updated" if seen and not promote_wire and not recover_stale else "new",
                "fingerprint": mark,
                "promote_wire": promote_wire,
                "signal": entry["signal"],
                "strength": entry["strength"],
                "discussion_id": entry.get("discussion_id", "") if source["adapter"] == "hacker_news" else "",
            }
        )
    return {"items": items, "seen": len(kept), "article_errors": 0, "first_error": "", "deferred": 0, "off_domain": 0,
            "invalid_links": invalid_links, "old_dated_api": old_dated}


def _feed_candidate_state(source: Dict, store: Store, entry: Dict, url: str, today: Optional[date]):
    mark = fingerprint(entry["title"], entry["summary"])
    seen = store.seen_item(url)
    promote_wire = _wire_promotion(store, source, url, seen)
    recover_stale = _stale_date_recovery(store, source, url, seen, mark, entry["published"], today)
    skip = bool(seen and not promote_wire and not recover_stale and
                (seen["fingerprint"] == mark or seen["source_url"] != source["url"]))
    return mark, seen, promote_wire, recover_stale, skip


def _collect_feed(source: Dict, text: str, final_url: str, domain: str, store: Store, fetcher: Fetcher,
                  today: Optional[date] = None) -> Dict:
    # A generous read first, because excluded titles shouldn't use up the item limit.
    parsed = parse_feed(text, final_url, max_items=FEED_READ_LIMIT, today=today)
    # A valid feed can contain only prereleases, dependency artifacts or
    # out-of-scope links. That is a successful read, not an empty/broken feed.
    readable = len(parsed)
    pypi_excluded = 0
    if source.get("pypi_project") in PYPI_PROJECTS:
        parsed = _pypi_package_entries(parsed, source["pypi_project"])
        pypi_excluded = readable - len(parsed)
    entries = _with_feed_links(_without_excluded_titles(parsed, source), source)
    # A feed can publish the same canonical link with different titles or
    # tracking parameters. Only valid, unique, same-domain URLs use up the
    # source cap. A rejected link must not displace a genuine local article.
    candidates = []
    unique_urls = set()
    invalid_links = 0
    skipped_off_domain = 0
    eligible = 0
    old_dated = 0
    cutoff = (today - timedelta(days=scoring.MAX_FRESHNESS_DAYS)).isoformat() if today is not None else ""
    limit = int(source.get("max_items", 8))
    recovery_enabled = source.get("recover_recent_feed_gaps") is True and today is not None
    recent_cutoff = (today - timedelta(days=WIRE_KEEP_DAYS)).isoformat() if recovery_enabled else ""
    recovery_pool = []
    for entry in _on_topic(entries, source):
        try:
            url = canonical_url(entry["link"])
        except ValueError:
            invalid_links += 1
            continue
        if url in unique_urls:
            continue
        unique_urls.add(url)
        if not host_in_domain(_host(url), domain):
            skipped_off_domain += 1
            continue
        # An explicit old publication date cannot be replaced by an article
        # fetch; record it as stale without using a fresh/unknown candidate slot.
        # Modification-only and undated entries may still yield a real date on
        # a permitted article page, so they remain eligible here.
        published = entry.get("published") or ""
        if eligible >= limit:
            # Only an opted-in feed inspects the remaining already-fetched entries.
            # Never recover an old, unknown/future, duplicate or previously seen URL.
            if (recovery_enabled and recent_cutoff <= published <= today.isoformat()
                    and store.seen_item(url) is None):
                recovery_pool.append((entry, url, False))
                if len(recovery_pool) >= min(2, limit):
                    break
            continue
        known_old = bool(cutoff and published and published < cutoff)
        candidates.append((entry, url, known_old))
        if known_old:
            old_dated += 1
            continue
        eligible += 1
        if eligible >= limit and not recovery_enabled:
            break
    # A quiet primary cap has no actionable entries. Fill at most two unused
    # slots from explicitly recent unseen feed entries, never on a busy scan.
    # Normal conditional requests, source cadence, article and retry limits remain.
    recovery_selected = 0
    if recovery_pool and candidates and all(_feed_candidate_state(source, store, row, url, today)[4]
                                            for row, url, _ in candidates):
        candidates.extend(recovery_pool)
        recovery_selected = len(recovery_pool)
    # Wire-only sources supply headlines, so their article pages are never read.
    read_articles = source.get("read_articles", not source.get("wire_only"))
    retry_not_before = ""
    items: List[Dict] = []
    article_errors = 0
    failures_in_a_row = 0
    deferred = 0
    first_error = ""
    for entry, url, known_old in candidates:
        mark, seen, promote_wire, recover_stale, skip = _feed_candidate_state(source, store, entry, url, today)
        if skip:
            continue
        # A prefix gives bare titles meaning without duplicating an already
        # publisher-labelled release title. The raw feed fingerprint is unchanged.
        prefix = str(source.get("title_prefix") or "")
        title = entry["title"]
        if prefix and not title.casefold().startswith(prefix.casefold()):
            title = prefix + title
        item = {
            "title": title,
            "description": entry["summary"],
            "text": "",
            "url": url,
            "feed_updated": entry.get("feed_updated", ""),
            "feed_category": entry.get("feed_category", ""),
            "published": entry["published"],
            "published_at": entry.get("published_at", ""),
            "published_source": "feed:entry" if entry["published"] else "unknown",
            "status": "updated" if seen and not promote_wire and not recover_stale else "new",
            "fingerprint": mark,
            "promote_wire": promote_wire,
        }
        # Some feeds carry only a title. Read the article only when the feed isn't enough.
        if not known_old and len(entry["summary"]) < SHORT_SUMMARY_CHARS and read_articles:
            if failures_in_a_row >= ARTICLE_FAILURE_LIMIT:
                if not entry["summary"]:
                    deferred += 1
                    continue
            else:
                try:
                    info = parse_page(fetcher.get(url, allowed_domain=domain).text, url)
                    failures_in_a_row = 0
                    item["text"] = str(info["text"])
                    item["description"] = entry["summary"] or _description(info, source)
                    if not item["published"] and info["published"]:
                        item["published"] = str(info["published"])
                        item["published_at"] = ""
                        item["published_source"] = str(info["published_source"])
                except FetchError as exc:
                    article_errors += 1
                    failures_in_a_row += 1
                    first_error = first_error or exc.reason
                    if exc.retry_not_before:
                        retry_not_before = max(retry_not_before, exc.retry_not_before)
                        failures_in_a_row = ARTICLE_FAILURE_LIMIT
                    # A temporary failure shouldn't store a blank summary for good. Try next scan.
                    if exc.retryable and not entry["summary"]:
                        deferred += 1
                        continue
        items.append(item)
    return {
        "old_dated_feed": old_dated,
        "pypi_excluded": pypi_excluded,
        "recent_gap_candidates": recovery_selected,
        "items": items,
        # A feed whose entries are all off topic was still read fine, so that isn't "empty".
        "seen": len(candidates) or readable,
        "article_errors": article_errors,
        "first_error": first_error,
        "deferred": deferred,
        "invalid_links": invalid_links,
        "off_domain": skipped_off_domain,
        "retry_not_before": retry_not_before,
    }


def _collect_changelog(source: Dict, text: str, final_url: str, store: Store, today: date) -> Dict:
    expected_url, name, parser = CHANGELOG_SOURCES[source["kind"]]
    is_build = source["kind"] == "lm_studio_changelog"
    if final_url != expected_url:
        raise FeedError(name + " redirected away from its exact stable listing")
    rows, rejected = parser(text, today)
    if not rows:
        raise FeedError(name + " had no valid stable version cards")
    # The source date is the publisher-listed build date, not the original
    # version release date. The first Wire event date is immutable; newer
    # builds update the title/summary plus explicit latest build date signal.
    with store.reader() as conn:
        prior = {row["url"]: dict(row) for row in conn.execute(
            "SELECT url, headline, signal FROM headlines WHERE source_name = ?", (name,))}
    items = []
    cutoff = (today - timedelta(days=scoring.MAX_FRESHNESS_DAYS)).isoformat()
    candidates = [row for row in rows if row["published"] >= cutoff][:source.get("max_items", 3)]
    for row in candidates:
        url, title, day = row["link"], row["title"], row["published"]
        old = prior.get(url)
        if old and is_build:
            build_match = re.search(r"\(Build ([1-9][0-9]{0,5})\)$", old["headline"])
            date_match = re.search(r"Publisher listing: Build [1-9][0-9]{0,5} dated ([0-9]{4}-[0-9]{2}-[0-9]{2})", old["signal"])
            if (build_match and row["build"] < int(build_match[1])) or (date_match and day < date_match[1]):
                continue
        mark, seen, promote_wire, recover_stale, skip = _feed_candidate_state(source, store, row, url, today)
        if skip or (seen and seen["outcome"] == "wire" and not old):
            # Already-retained version aged out; do not recapture its URL as a new release.
            continue
        if is_build:
            provenance = "changelog:listed_build_day"
            signal = f"Publisher listing: Build {row['build']} dated {day}. First recorded build date retained; builds share this version URL. Not first release timestamp."
        else:
            provenance = "changelog:listed_version_day"
            signal = f"Publisher listing: {title} dated {day}. First recorded version date retained. No exact release time or iOS app build inferred."
        items.append({"title": title, "description": row["summary"], "text": "", "url": url,
                      "published": day, "published_at": "", "published_source": provenance,
                      "signal": signal,
                      "status": "updated" if seen and not recover_stale else "new",
                      "fingerprint": mark, "promote_wire": False})
    return {"items": items, "seen": len(rows), "article_errors": 0, "first_error": "",
            "deferred": rejected, "invalid_links": 0, "off_domain": 0, "changelog_rejected": rejected}


def _collect_page(source: Dict, text: str, final_url: str, domain: str, store: Store, fetcher: Fetcher, force: bool) -> Dict:
    listing = parse_page(text, final_url)
    include = re.compile(source["article_path"])
    exclude = re.compile(source["article_path_exclude"]) if source.get("article_path_exclude") else None
    listing_url = canonical_url(final_url)
    candidates: List[str] = []
    invalid_links = 0
    for href, _label in listing["links"]:
        try:
            url = canonical_url(href)
        except ValueError:
            invalid_links += 1
            continue
        path = re.sub(r"^https?://[^/]+", "", url)
        if url == listing_url or url in candidates:
            continue
        if not host_in_domain(_host(url), domain) or not include.search(path):
            continue
        if exclude and exclude.search(path):
            continue
        candidates.append(url)
    candidates = candidates[: int(source.get("max_items", 8))]

    items: List[Dict] = []
    article_errors = 0
    failures_in_a_row = 0
    first_error = ""
    attempted = 0
    retry_not_before = ""
    for url in candidates:
        seen = store.seen_item(url)
        promote_wire = _wire_promotion(store, source, url, seen)
        if seen and not promote_wire and (not force or seen["source_url"] != source["url"]):
            continue
        if failures_in_a_row >= ARTICLE_FAILURE_LIMIT:
            break
        attempted += 1
        try:
            info = parse_page(fetcher.get(url, allowed_domain=domain).text, url)
            failures_in_a_row = 0
        except FetchError as exc:
            article_errors += 1
            failures_in_a_row += 1
            first_error = first_error or exc.reason
            if exc.retry_not_before:
                retry_not_before = max(retry_not_before, exc.retry_not_before)
                failures_in_a_row = ARTICLE_FAILURE_LIMIT
            continue
        if not info["title"]:
            article_errors += 1
            first_error = first_error or "page has no title"
            continue
        description = _description(info, source, listing_description=str(listing["description"]))
        mark = fingerprint(str(info["title"]), description)
        if seen and not promote_wire and seen["fingerprint"] == mark:
            continue
        items.append(
            {
                "title": str(info["title"]),
                "description": description,
                "text": str(info["text"]),
                "url": url,
                "published": str(info["published"]),
                "published_at": "",
                "published_source": str(info["published_source"]),
                "status": "updated" if seen and not promote_wire else "new",
                "fingerprint": mark,
                "promote_wire": promote_wire,
            }
        )
    return {
        "items": items,
        "seen": len(candidates),
        "article_errors": article_errors,
        "first_error": first_error,
        "attempted": attempted,
        "retry_not_before": retry_not_before,
        "deferred": 0,
        "off_domain": 0,
        "invalid_links": invalid_links,
    }


def _host(url: str) -> str:
    return web_url_parts(url).hostname or ""


def collect_source(source: Dict, state: Dict, store: Store, fetcher: Fetcher, force: bool, now: datetime,
                   today: Optional[date] = None) -> Dict:
    domain = site_domain(source["url"])
    result: Dict = {"source": source, "status": "ok", "detail": "", "items": [], "seen": 0, "network_error": False}
    try:
        # Validators refer to a particular successful representation, not to
        # every expanded URL under a common rolling source identity. All current
        # rolling endpoints are queried once as usual, without stale validators.
        rolling = bool(URL_DATE_TOKEN.search(source["url"]))
        can_validate = not force and not rolling and bool(parse_ts(state.get("last_success")))
        etag = (state.get("etag") or "") if can_validate else ""
        last_modified = (state.get("last_modified") or "") if can_validate else ""
        fetched = fetcher.get(
            expand_url(source["url"], now), allowed_domain=domain,
            etag=etag, last_modified=last_modified,
        )
        if fetched.not_modified or fetched.status == 304:
            if fetched.status != 304 or not (etag or last_modified):
                result.update(status="error", detail="HTTP 304 without a conditional request backed by a successful read; no content checked.")
                return result
            result.update(status="not_modified", detail="Server confirmed unchanged against the last successful read.", etag=etag, last_modified=last_modified)
            return result
        result.update(etag="" if rolling else fetched.etag, last_modified="" if rolling else fetched.last_modified)
        if source["kind"] == "api":
            # No results is a normal answer here, unlike a feed or page with nothing readable.
            collected = _collect_api(source, fetched.text, store, today=today or now.astimezone().date())
        elif source["kind"] in CHANGELOG_SOURCES:
            collected = _collect_changelog(source, fetched.text, fetched.final_url, store,
                                              today or now.astimezone().date())
        elif source["kind"] == "feed" or looks_like_feed(fetched.text):
            collected = _collect_feed(source, fetched.text, fetched.final_url, domain, store, fetcher,
                                      today=today or now.astimezone().date())
            if not collected["seen"]:
                result.update(status="empty", detail="The feed had no readable entries. The feed format may have changed.")
                return result
        else:
            collected = _collect_page(source, fetched.text, fetched.final_url, domain, store, fetcher, force)
            if not collected["seen"]:
                detail = "No article links found. The page layout may have changed."
                if collected.get("invalid_links"):
                    detail += " %d invalid web links ignored." % collected["invalid_links"]
                result.update(status="empty", detail=detail)
                return result
            if collected["attempted"] and collected["article_errors"] >= collected["attempted"]:
                result.update(status="error", detail="All %d article pages failed to load (%s)." % (collected["attempted"], collected["first_error"]),
                              retry_not_before=collected.get("retry_not_before") or None)
                return result
        result.update(items=collected["items"], seen=collected["seen"], retry_not_before=collected.get("retry_not_before") or None)
        if collected["article_errors"] or collected["deferred"]:
            result["coverage_partial"] = True
            # Otherwise the next scan gets a 304 and never retries what failed here.
            result.update(etag="", last_modified="")
        notes = []
        if collected.get("pypi_excluded"):
            count = collected["pypi_excluded"]
            notes.append("%d package %s outside exact triplet/link scope omitted" % (count, "entry" if count == 1 else "entries"))
        if collected.get("changelog_rejected"):
            notes.append("%d invalid or ambiguous %s cards omitted" % (collected["changelog_rejected"], source["name"]))
        if collected.get("recent_gap_candidates"):
            notes.append("%d recent unseen feed candidates selected beyond the quiet cap" % collected["recent_gap_candidates"])
        if collected["article_errors"]:
            notes.append("%d article pages failed (%s)" % (collected["article_errors"], collected["first_error"]))
        if collected.get("old_dated_api"):
            notes.append("%d old-dated API candidates did not use eligible slots" % collected["old_dated_api"])
        if collected.get("old_dated_feed"):
            notes.append("%d explicitly old feed candidates did not use eligible slots or article requests" % collected["old_dated_feed"])
        if collected.get("invalid_links"):
            notes.append("%d invalid web links ignored" % collected["invalid_links"])
        if collected["off_domain"]:
            notes.append("%d off-domain links ignored" % collected["off_domain"])
        if collected.get("retry_not_before") and not any(collected["retry_not_before"] in note for note in notes):
            notes.append("Server Retry-After until %s" % collected["retry_not_before"])
        result["detail"] = "; ".join(notes)
        if source["kind"] == "api" and is_hub_source(source):
            # Re-use the one already-fetched response, including listings beyond
            # the news cap. The adapter is pure; no model-card requests occur.
            payload = json.loads(fetched.text)
            accepted = _on_topic(_without_excluded_titles(ADAPTERS[source["adapter"]](payload), source), source)
            result["catalog_candidates"] = catalog_candidates(source, payload, accepted)
            result["items"] = [item for item in result["items"]
                               if item.get("promote_wire") or not metadata_only(
                                   store, source, store.seen_item(item["url"]), item["url"])]
    except RobotsBlocked as exc:
        result.update(status="robots_blocked", detail=exc.reason)
    except FetchError as exc:
        result.update(status="error", detail=exc.reason, network_error=exc.network,
                      retry_not_before=exc.retry_not_before)
    except (FeedError, AdapterError) as exc:
        result.update(status="error", detail=str(exc))
    except Exception as exc:  # A bug in one source must not take down the whole scan.
        result.update(status="error", detail="Unexpected %s: %s" % (type(exc).__name__, exc))
    return result


# Explicit version markers and bare semver triplets are strong disagreement
# evidence. A generic decimal price, elapsed time or IP address is not a version.
PREFIXED_RELEASE_VERSION = re.compile(
    r"(?<![a-z0-9_.])(?:v|version\s+)(\d+(?:\.\d+)+(?:[-+][a-z0-9]+(?:[.-][a-z0-9]+)*)?)(?![a-z0-9_]|\.\d)", re.I
)
SEMVER_TRIPLET = re.compile(
    r"(?<![a-z0-9_.])(\d+\.\d+\.\d+(?:[-+][a-z0-9]+(?:[.-][a-z0-9]+)*)?)(?![a-z0-9_]|\.\d)", re.I
)


def release_versions(title: str) -> set:
    return {match.lower() for pattern in (PREFIXED_RELEASE_VERSION, SEMVER_TRIPLET)
            for match in pattern.findall(title)}


def _cluster(assessed: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
    """Group exact URLs, or compatible similar titles from distinct publishers.

    A different URL from the same configured source is a distinct record.
    Conflicting explicit version labels are evidence against fuzzy merging.
    """
    ordered = sorted(assessed, key=lambda entry: entry["assessment"]["score"], reverse=True)
    versions = {id(entry): release_versions(entry["item"]["title"]) for entry in ordered}
    kept: List[Dict] = []
    merged: List[Dict] = []
    for entry in ordered:
        for existing in kept:
            same_page = existing["item"]["url"] == entry["item"]["url"]
            different_source = existing["source"]["url"] != entry["source"]["url"]
            left, right = versions[id(existing)], versions[id(entry)]
            versions_compatible = not left or not right or bool(left & right)
            if same_page or (different_source and versions_compatible
                             and similarity(existing["item"]["title"], entry["item"]["title"]) >= CLUSTER_THRESHOLD):
                if entry["source"]["name"] != existing["source"]["name"]:
                    existing["also"].append(entry["source"]["name"])
                merged.append(entry)
                break
        else:
            entry["also"] = []
            kept.append(entry)
    return kept, merged


def _watch_category(assessment: Dict) -> Tuple[str, str]:
    if assessment["frontier"]:
        return "Frontier Watch", "Is it actually available at home yet? Check access, price, and device support."
    if assessment["repeat_marker"]:
        return "Momentum", "Keeps coming up. Is there a real use behind the repeat coverage?"
    return "Confirmation Gap", "Weak signal so far. Wait for a clear at-home use or a stronger source."


def _feed_date_note(item: Dict) -> str:
    if item.get("feed_updated") and not item.get("published"):
        return "Feed modified %s (date reported at capture; publication date not supplied)" % item["feed_updated"]
    return ""


def _save_entry(conn, entry: Dict, run_id: str, run_date: str, now: datetime) -> Dict:
    item, source, a = entry["item"], entry["source"], entry["assessment"]
    url = item["url"]
    access_parts = [a["device_access"], a["technical_barrier"]]
    if a["on_device"]:
        access_parts.append("Runs locally")
    access = " | ".join(access_parts)
    summary = _shorten(item["description"])
    signal = item.get("signal", "")
    # Preserve HN metadata in notes, even when the attention signal supplies the
    # entire visible summary. Never include the technical ID in that summary.
    discussion = (re.search(r"(?:^|\n)(HN discussion ID: [1-9][0-9]{0,19}(?:; posted: [0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)?)\Z", signal)
                  if source.get("adapter") == "hacker_news" else None)
    if discussion:
        signal = signal[:discussion.start()]
    if not summary and signal:
        # API results link to pages we never read, so all we can report is the attention.
        summary, signal = "%s." % signal, ""
    summary = summary or "No summary on the source page."
    note_parts = []
    if a["flags"]:
        note_parts.append("Flags: %s" % ", ".join(a["flags"]))
    if signal:
        note_parts.append(signal)
    date_note = _feed_date_note(item)
    if date_note:
        note_parts.append(date_note)
    if source.get("caution"):
        note_parts.append(source["caution"])
    if entry["also"]:
        note_parts.append("Also reported by %s" % ", ".join(sorted(set(entry["also"]))))
    notes = ". ".join(part.rstrip(".") for part in note_parts)
    if discussion:
        notes = ("%s\n" % notes if notes else "") + discussion.group(1)
    shown_date = item["published"] or run_date
    created: Dict = {"finding": None, "updated": None, "watch": None}

    existing = conn.execute("SELECT finding_id, first_run_id FROM findings WHERE source_url = ?", (url,)).fetchone()
    if a["priority"] in ("High", "Medium") or existing:
        row = {
            "finding_id": stable_id("F", url),
            "source_url": url,
            "run_id": run_id,
            "first_run_id": existing["first_run_id"] if existing else run_id,
            "date": shown_date,
            "captured_at": iso(now),
            "headline": item["title"],
            "category": source["category"],
            "tool_or_company": source["company"],
            "summary": summary,
            "at_home_use": a["at_home_use"],
            "source_name": source["name"],
            "source_tier": source["trust_tier"],
            "device_access_technical_barrier": access,
            "priority": a["priority"],
            "score": a["score"],
            "score_breakdown": json.dumps(a["breakdown"], sort_keys=True),
            "repeat_relevance_marker": a["repeat_marker"],
            "status": "Updated" if existing else "New",
            "notes": notes,
        }
        columns = ", ".join(row)
        placeholders = ", ".join("?" for _ in row)
        conn.execute("INSERT OR REPLACE INTO findings (%s) VALUES (%s)" % (columns, placeholders), tuple(row.values()))
        created["updated" if existing else "finding"] = row

    if a["priority"] == "Low" or a["frontier"] or a["repeat_marker"]:
        category, needs = _watch_category(a)
        known = conn.execute("SELECT run_id, date_added FROM watchlist WHERE source_url = ?", (url,)).fetchone()
        watch = {
            "watch_id": stable_id("W", url),
            "source_url": url,
            "run_id": known["run_id"] if known else run_id,
            "date_added": known["date_added"] if known else run_date,
            "item_trend": item["title"],
            "category": category,
            "why_watched": summary,
            "what_needs_confirmation": needs,
            "source_lead": source["name"],
            "priority": a["priority"],
            "status": "Watching",
            "last_reviewed": run_date,
            "notes": notes,
        }
        columns = ", ".join(watch)
        placeholders = ", ".join("?" for _ in watch)
        conn.execute("INSERT OR REPLACE INTO watchlist (%s) VALUES (%s)" % (columns, placeholders), tuple(watch.values()))
        if not known:
            created["watch"] = watch
    return created


def _save_headline(conn, entry: Dict, run_id: str, now: datetime) -> bool:
    """Put one item on the news wire. Returns True when it is a headline the wire didn't have."""
    item, source = entry["item"], entry["source"]
    url = item["url"]
    summary = _shorten(item["description"], WIRE_SUMMARY_LIMIT)
    signal = item.get("signal", "") or _feed_date_note(item)
    # Keep the publisher's explicit content format on the Wire without a schema
    # change or arbitrary feed text. It is not a release/availability claim.
    formats = {"publisher_webinar": "webinar", "publisher_demo": "demonstration", "publisher_guide": "guide"}
    labels = [label for flag, label in formats.items() if flag in entry.get("assessment", {}).get("flags", [])]
    if source.get("name") == "OpenAI News" and len(labels) == 1:
        signal = " · ".join(part for part in (signal, "Publisher RSS format: " + labels[0]) if part)
    known = conn.execute("SELECT source_name FROM headlines WHERE url = ?", (url,)).fetchone()
    if known:
        # The first source to report a page keeps it, the same rule the findings follow.
        if known["source_name"] == source["name"]:
            conn.execute(
                "UPDATE headlines SET headline = ?, summary = ?, signal = ? WHERE url = ?",
                (item["title"], summary, signal, url),
            )
        return False
    conn.execute(
        """
        INSERT INTO headlines (url, run_id, date, published_at, captured_at, headline, summary,
                               source_name, company, desk, source_tier, signal)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            url,
            run_id,
            item.get("published") or "",
            item.get("published_at") or "",
            iso(now),
            item["title"],
            summary,
            source["name"],
            source["company"],
            source.get("desk", DEFAULT_DESK),
            source["trust_tier"],
            signal,
        ),
    )
    return True


def _remember(conn, entry: Dict, outcome: str, now: datetime) -> None:
    item = entry["item"]
    # The Wire row and its original publisher remain intact. A fresh Radar
    # decision may take ownership of the dedup ledger exactly once.
    promote = item.get("promote_wire", False) and outcome in ("stored", "merged", "set_aside")
    conn.execute(
        """
        INSERT INTO seen_items (url, source_url, fingerprint, outcome, first_seen, last_seen)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(url) DO UPDATE SET source_url = excluded.source_url, fingerprint = excluded.fingerprint,
                                      outcome = excluded.outcome, last_seen = excluded.last_seen
        WHERE seen_items.source_url = excluded.source_url OR (? AND seen_items.outcome = 'wire')
        """,
        (item["url"], entry["source"]["url"], item["fingerprint"], outcome, iso(now), iso(now), bool(promote)),
    )


def _save_source_state(conn, result: Dict, state: Dict, now: datetime) -> None:
    source = result["source"]
    failed = result["status"] in FAILED_STATUSES
    if result["status"] == "offline":
        # The laptop being offline says nothing about the site, so it doesn't count against it.
        failures = state.get("consecutive_failures") or 0
        circuit_until = state.get("circuit_open_until")
    else:
        failures = (state.get("consecutive_failures") or 0) + 1 if failed else 0
        # A circuit breaker stops a broken site being hit on every scan. It reopens after the cooldown.
        circuit_until = iso(now + CIRCUIT_COOLDOWN) if failures >= CIRCUIT_FAILURE_LIMIT else None
    conn.execute(
        """
        INSERT INTO source_state (url, name, status, detail, last_checked, last_success, etag, last_modified,
                                  consecutive_failures, circuit_open_until, items_seen, items_emitted, retry_not_before)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(url) DO UPDATE SET
          name = excluded.name, status = excluded.status, detail = excluded.detail,
          last_checked = excluded.last_checked, last_success = excluded.last_success,
          etag = excluded.etag, last_modified = excluded.last_modified,
          consecutive_failures = excluded.consecutive_failures, circuit_open_until = excluded.circuit_open_until,
          items_seen = excluded.items_seen, items_emitted = excluded.items_emitted,
          retry_not_before = excluded.retry_not_before
        """,
        (
            source["url"],
            source["name"],
            result["status"],
            result.get("detail", ""),
            iso(now),
            state.get("last_success") if failed else iso(now),
            state.get("etag") if failed else (result.get("etag") or ""),
            state.get("last_modified") if failed else (result.get("last_modified") or ""),
            failures,
            circuit_until,
            result.get("seen", 0),
            len(result.get("items", [])),
            result.get("retry_not_before") or None,
        ),
    )


class _ScanLock:
    """One scan at a time across the server and the command line. The OS frees it on a crash."""

    def __init__(self, path: Path):
        self.path = path
        self.handle = None

    def __enter__(self):
        self.handle = open(self.path, "w")
        try:
            fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.handle.close()
            raise ScanInProgress("another scan is already running") from exc
        return self

    def __exit__(self, *exc_info):
        fcntl.flock(self.handle, fcntl.LOCK_UN)
        self.handle.close()


def _new_run_id(conn, moment: datetime) -> str:
    # UTC, because IDs are sorted as text to find the latest run. Local time would sort
    # wrongly after a clock change or a flight west.
    base = "FF-%s" % moment.astimezone(timezone.utc).strftime("%Y-%m-%d-%H%M%S")
    run_id, suffix = base, 2
    while conn.execute("SELECT 1 FROM runs WHERE run_id = ?", (run_id,)).fetchone():
        run_id, suffix = "%s-%d" % (base, suffix), suffix + 1
    return run_id


def _tidy_item(item: Dict, today: date) -> None:
    """Fix what a source got wrong before scoring trusts it."""
    # Only the HN adapter supplies this validated ID. Encode it in the existing
    # Wire signal after fingerprinting; Radar takes it out before visible summary.
    story_id = item.get("discussion_id", "")
    if isinstance(story_id, str) and re.fullmatch(r"[1-9][0-9]{0,19}", story_id):
        marker = "HN discussion ID: " + story_id
        # Bind the exact posted time to this discussion ID, not to the Wire
        # row's immutable first source event. Reject the same far-future dates
        # that the ordinary date sanity check removes below.
        posted = parse_ts(item.get("published_at"))
        day = item.get("published") or ""
        if (posted is not None and posted.tzinfo is not None and day
                and day <= (today + timedelta(days=1)).isoformat() and iso(posted)[:10] == day):
            marker += "; posted: " + iso(posted)
        signal = item.get("signal", "")
        if signal != marker and not signal.endswith("\n" + marker):
            item["signal"] = ("%s\n" % signal if signal else "") + marker
    item["title"] = _shorten(item["title"], TITLE_LIMIT)
    published = item.get("published")
    # One day ahead is normal, because feeds use UTC. Further ahead is a typo or scheduling.
    if published and published > (today + timedelta(days=1)).isoformat():
        item["published"] = ""
        item["published_source"] = "unknown"
    if not item.get("published"):
        item["published_at"] = ""
    if item.get("feed_updated") and item["feed_updated"] > (today + timedelta(days=1)).isoformat():
        item["feed_updated"] = ""


def _write_report(store: Store, run_row: Dict, findings: List[Dict], watch: List[Dict], failed: List[Dict], paused: List[Dict]) -> Tuple[Optional[Path], str]:
    """A report problem must never undo a scan whose findings are already saved."""
    name = "%s.md" % run_row["run_id"]
    path = store.reports_dir / name
    try:
        path.write_text(render_report(run_row, findings, watch, failed, paused), encoding="utf-8")
    except OSError as exc:
        return None, "Could not write the report: %s" % exc
    return path, ""


def run_scan(
    store: Store,
    sources: List[Dict],
    fetcher: Optional[Fetcher] = None,
    trigger: str = "manual",
    force: bool = False,
    now: Optional[datetime] = None,
    today: Optional[date] = None,
) -> Dict:
    fetcher = fetcher or Fetcher()
    moment = now or now_utc()
    local_day = today or moment.astimezone().date()
    with _ScanLock(store.lock_path):
        result = _run_locked(store, sources, fetcher, trigger, force, moment, local_day)
        if result["status"] == "nothing_due":
            note = invalid_timing_note(result.get("sources", [])) + retry_deferral_note(result.get("sources", []))
            if note:
                result["summary"] = result.get("summary", "No sources due.") + note
        return result


def _run_locked(store, sources, fetcher, trigger, force, moment, local_day) -> Dict:
    enabled = [s for s in sources if s.get("enabled", True)]
    states = {s["url"]: store.source_state(s["url"]) for s in enabled}

    # Retry-After is a server boundary, not a preference. Preserve it across
    # runs, even when the owner requests a forced scan, and honor recorded
    # waits for other configured feeds on the same authority.
    with store.reader() as conn:
        deadlines = [dict(row) for row in conn.execute(
            "SELECT url, retry_not_before FROM source_state WHERE retry_not_before IS NOT NULL "
            "UNION ALL SELECT url, retry_not_before FROM server_retry_authority")]
    retry_hosts, invalid_retry_hosts = retry_boundaries(deadlines, moment)
    restore_gates = getattr(fetcher, "restore_retry_boundaries", None)
    if callable(restore_gates):
        restore_gates(retry_hosts, invalid_retry_hosts, moment)

    to_check: List[Dict] = []
    skipped: List[Dict] = []
    for source in enabled:
        state = states[source["url"]]
        authority = urlsplit(source["url"]).netloc.lower()
        issue = "server retry deadline for this authority" if authority in invalid_retry_hosts else timing_issue(state, source.get("cadence_hours", 24))
        if issue:
            skipped.append({"name": source["name"], "url": source["url"], "status": "not_due", "timing_invalid": True,
                            "detail": "Invalid saved timing (%s); no request was made." % issue})
            continue
        retry_at = retry_hosts.get(authority)
        if retry_at:
            skipped.append({"name": source["name"], "url": source["url"], "status": "not_due", "retry_deferred": True,
                            "detail": "Server Retry-After until %s" % iso(retry_at)})
            continue
        if not force and circuit_open(state, moment):
            pause = "Paused after repeated failures until %s." % state.get("circuit_open_until")
            previous = state.get("detail") or ""
            # Keep the diagnostic from the last actual check; don't append the
            # same pause message on each intervening scan.
            if state.get("status") == "circuit_open":
                detail = previous if previous.startswith(pause) else pause
            else:
                detail = pause + (" Previous check: " + previous if previous else "")
            skipped.append({"name": source["name"], "url": source["url"], "status": "circuit_open", "detail": detail})
            continue
        due, reason = source_due(source, state, moment)
        if not due and not force:
            skipped.append({"name": source["name"], "url": source["url"], "status": "not_due", "detail": reason})
            continue
        to_check.append(source)

    paused = [item for item in skipped if item["status"] == "circuit_open"]
    paused_note = (" %d source%s paused after repeated failures (not checked); coverage incomplete."
                   % (len(paused), "" if len(paused) == 1 else "s")) if paused else ""
    if not to_check:
        return {"run_id": None, "status": "nothing_due", "summary": "No sources due." + paused_note,
                "sources": skipped, "findings": 0, "updated": 0, "watchlist": 0, "headlines": 0}

    run_date = local_day.isoformat()
    with store.transaction() as conn:
        # The lock is held, so a row still marked running belongs to a scan that died.
        conn.execute("UPDATE runs SET status = 'interrupted' WHERE status = 'running'")
        previous = conn.execute(
            "SELECT run_date FROM runs WHERE status LIKE 'completed%' ORDER BY run_id DESC LIMIT 1"
        ).fetchone()
        run_id = _new_run_id(conn, moment)
        conn.execute(
            "INSERT INTO runs (run_id, trigger, status, started_at, run_date) VALUES (?, ?, 'running', ?, ?)",
            (run_id, trigger, iso(moment), run_date),
        )

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [
                pool.submit(collect_source, source, states[source["url"]], store, fetcher, force, moment, local_day)
                for source in to_check
            ]
            results = [future.result() for future in futures]

        # If nothing at all answered, the problem is the scan's own connection, not the sites.
        offline = all(result["network_error"] for result in results)
        if offline:
            for result in results:
                result.update(status="offline", detail="Couldn't reach it. The scan itself looks offline, so the next one will try again.")

        ledger = None  # Load history only when a fresh Radar candidate needs scoring.

        assessed: List[Dict] = []
        stale: List[Dict] = []
        set_aside: List[Dict] = []
        wire: List[Dict] = []
        wire_only: List[Dict] = []
        for result in results:
            source = result["source"]
            only_wire = source.get("wire_only")
            for item in result["items"]:
                _tidy_item(item, local_day)
                # Every candidate shares the exact age gate. Nothing stale or
                # Wire-only needs relevance calculations or history comparisons.
                _, too_old = freshness_evidence(item, local_day)
                if too_old:
                    stale.append({"item": item, "source": source, "assessment": {"stale": True}, "also": []})
                    continue
                if only_wire:
                    assessment = {"stale": False}
                else:
                    if ledger is None:
                        with store.reader() as conn:
                            ledger = conn.execute("SELECT source_url, headline FROM findings").fetchall()
                    prior = [row["headline"] for row in ledger if row["source_url"] != item["url"]]
                    assessment = assess(item, source, prior, local_day)
                entry = {"item": item, "source": source, "assessment": assessment, "also": []}
                # Everything fresh is news, including what the radar sets aside below.
                wire.append(entry)
                if only_wire:
                    wire_only.append(entry)
                elif source.get("require_usable") and not assessment["usable"]:
                    # A busy forum is mostly opinion, which isn't an opportunity.
                    set_aside.append(entry)
                else:
                    assessed.append(entry)
        kept, merged = _cluster(assessed)

        new_findings: List[Dict] = []
        updated_findings: List[Dict] = []
        new_watch: List[Dict] = []
        new_headlines = 0
        failed = [r for r in results if r["status"] in FAILED_STATUSES]
        checked = len(results)
        failed_note = " %d could not be read." % len(failed) if failed else ""
        with store.transaction() as conn:
            remembered_urls = set()

            def remember_once(entry: Dict, outcome: str) -> None:
                # A ranked winner may share its exact URL with another source
                # in the same run. Store its winning outcome and matching
                # fingerprint together, not whichever loop happens to run last.
                url = entry["item"]["url"]
                if url not in remembered_urls:
                    _remember(conn, entry, outcome, moment)
                    remembered_urls.add(url)

            # The same order the dashboard uses, so the memo's top item matches its lead story.
            ranked = sorted(kept, key=lambda e: e["assessment"]["score"], reverse=True)
            ranked.sort(key=lambda e: e["item"].get("published") or "", reverse=True)
            ranked.sort(key=lambda e: PRIORITY_RANK[e["assessment"]["priority"]])
            for entry in ranked:
                created = _save_entry(conn, entry, run_id, run_date, moment)
                if created["finding"]:
                    new_findings.append(created["finding"])
                if created["updated"]:
                    updated_findings.append(created["updated"])
                if created["watch"]:
                    new_watch.append(created["watch"])
                remember_once(entry, "stored")
            for entry in merged:
                remember_once(entry, "merged")
            for entry in set_aside:
                remember_once(entry, "set_aside")
            for entry in wire_only:
                remember_once(entry, "wire")
            for entry in stale:
                remember_once(entry, "stale")
            for entry in wire:
                new_headlines += 1 if _save_headline(conn, entry, run_id, moment) else 0
            conn.execute("DELETE FROM headlines WHERE captured_at < ?", (iso(moment - timedelta(days=WIRE_KEEP_DAYS)),))
            for result in results:
                save_observations(conn, result, moment)
                _save_source_state(conn, result, states[result["source"]["url"]], moment)
            prune_observations(conn)
            # Persist actual request and responding authorities, not synthetic
            # source records. Keep malformed saved waits blocked; prune only
            # verified expired deadlines and never shorten a valid gate.
            for row in conn.execute("SELECT url,retry_not_before FROM server_retry_authority").fetchall():
                deadline = aware_time(row["retry_not_before"])
                if deadline is not None and deadline <= moment:
                    conn.execute("DELETE FROM server_retry_authority WHERE url=?", (row["url"],))
            snapshot = getattr(fetcher, "retry_boundaries_snapshot", None)
            if callable(snapshot):
                for authority, deadline in snapshot().items():
                    until = aware_time(deadline)
                    if until is None or until <= moment or authority in invalid_retry_hosts:
                        continue
                    authority_url = "https://" + authority + "/"
                    previous_deadline_row = conn.execute("SELECT retry_not_before FROM server_retry_authority WHERE url=?",
                                            (authority_url,)).fetchone()
                    if previous_deadline_row is not None:
                        old_until = aware_time(previous_deadline_row["retry_not_before"])
                        if old_until is None or old_until >= until:
                            continue
                    conn.execute("""INSERT INTO server_retry_authority(url,retry_not_before) VALUES(?,?)
                        ON CONFLICT(url) DO UPDATE SET retry_not_before=excluded.retry_not_before""",
                        (authority_url, until.isoformat().replace("+00:00", "Z")))
            for item in skipped:
                if item["status"] == "circuit_open":
                    conn.execute("UPDATE source_state SET status = 'circuit_open', detail = ? WHERE url = ?", (item["detail"], item["url"]))

            highlights = new_findings or updated_findings
            partial_count = sum(bool(result.get("coverage_partial")) for result in results)
            incomplete = bool(failed or offline or partial_count or any(
                item.get("status") == "circuit_open" or item.get("timing_invalid") or item.get("retry_deferred")
                for item in skipped))
            top = memo_takeaway(highlights, new_headlines, len(new_watch), incomplete)
            summary = (
                "Checked %d sources.%s Found %d new Radar findings, %d updated Radar findings, and %d new Watchlist items. %d too old to count."
                % (checked, failed_note, len(new_findings), len(updated_findings), len(new_watch), len(stale))
            )
            if set_aside:
                summary += " %d set aside as discussion with no clear use." % len(set_aside)
            summary += " %d new on the news wire." % new_headlines
            if partial_count:
                summary += " %d source%s with incomplete article coverage." % (partial_count, "" if partial_count == 1 else "s")
            if offline:
                summary = "Couldn't reach any of the %d sources. The scan itself looks offline, so nothing was checked." % checked
            summary += paused_note
            start_day = previous["run_date"] if previous else (local_day - timedelta(days=60)).isoformat()
            status = "offline" if offline else "failed" if len(failed) == checked else "completed_with_errors" if failed else "completed"
            summary += invalid_timing_note(skipped)
            summary += retry_deferral_note(skipped)
            conn.execute(
                """
                UPDATE runs SET status = ?, finished_at = ?, time_range = ?, summary = ?, top_takeaway = ?,
                       num_findings = ?, num_updated = ?, num_watchlist_items = ?, num_headlines = ?, sources_json = ?
                WHERE run_id = ?
                """,
                (
                    status,
                    iso(now_utc()),
                    "%s to %s" % (start_day, run_date),
                    summary,
                    top,
                    len(new_findings),
                    len(updated_findings),
                    len(new_watch),
                    new_headlines,
                    json.dumps(
                        [{"name": r["source"]["name"], "url": r["source"]["url"], "status": r["status"], "detail": r.get("detail", ""), "seen": r.get("seen", 0), "emitted": len(r["items"])} for r in results] + skipped
                    ),
                    run_id,
                ),
            )

        report_path, report_warning = None, ""
        if new_findings or updated_findings or new_watch:
            run_row = {"run_id": run_id, "time_range": "%s to %s" % (start_day, run_date), "summary": summary}
            failed_names = [{"name": r["source"]["name"]} for r in failed]
            report_path, report_warning = _write_report(store, run_row, new_findings + updated_findings, new_watch, failed_names, paused)
            if report_path:
                with store.transaction() as conn:
                    conn.execute("UPDATE runs SET report_name = ? WHERE run_id = ?", (report_path.name, run_id))
    except BaseException:
        with store.transaction() as conn:
            conn.execute("UPDATE runs SET status = 'failed', finished_at = ? WHERE run_id = ?", (iso(now_utc()), run_id))
        raise

    return {
        "run_id": run_id,
        "status": status,
        "summary": summary,
        "top_takeaway": top,
        "findings": len(new_findings),
        "updated": len(updated_findings),
        "watchlist": len(new_watch),
        "headlines": new_headlines,
        "stale": len(stale),
        "set_aside": len(set_aside),
        "merged": len(merged),
        "report": str(report_path) if report_path else "",
        "report_warning": report_warning,
        "sources": [
            {"name": r["source"]["name"], "status": r["status"], "detail": r.get("detail", ""), "seen": r.get("seen", 0), "emitted": len(r["items"])}
            for r in results
        ] + skipped,
    }

