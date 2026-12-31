"""Fail closed at the scan-to-publish boundary without reading any live source.

This verifies the freshly built static artifact, not the eventual Pages cache.
Failure messages are fixed strings; no untrusted headline, URL or report content
is echoed into GitHub Actions logs.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from . import DATA_SCHEMA_VERSION
from .scan_history import run_id_order
from .site import REPOSITORY, WIRE_SUPPLEMENT_VERSION
from .state import DB_NAME
from .timeutil import iso, parse_ts

ROOT = Path(__file__).resolve().parent.parent
COLLECTIONS = ("headlines", "findings", "summaries", "scanHistory",
               "watchlist", "foundationalTools", "sources")


class SnapshotError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise SnapshotError(message)


def regular(path):
    return path.is_file() and not path.is_symlink()


def reject_constant(_value):
    raise ValueError("Non-standard JSON constant")


def payload(path):
    require(regular(path), "A required JSON file is missing or not regular.")
    try:
        result = json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)
    except (ValueError, OSError):
        raise SnapshotError("A required JSON file could not be decoded.") from None
    require(isinstance(result, dict), "A JSON payload is not an object.")
    return result


def rows(payload, key):
    value = payload.get(key)
    require(isinstance(value, list) and all(isinstance(row, dict) for row in value),
            "A required data collection is missing or malformed.")
    return value


def exact_ids(records, key, error):
    identities = set()
    for row in records:
        value = row.get(key)
        require(isinstance(value, str) and bool(value) and value not in identities, error)
        identities.add(value)
    return identities


def wire_urls(headlines):
    return exact_ids(headlines, "url", "Wire has a missing or duplicate exact URL.")


def verify_saved_identities(state_dir, wire, data):
    database = Path(state_dir) / DB_NAME
    require(regular(database), "Working history database is missing or not regular.")
    # All four collections are unbounded in a complete dashboard export.
    # Compare identity sets, not the latest-view cap or the memo/history slices.
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        conn.execute("BEGIN")
        saved_wire = {row[0] for row in conn.execute("SELECT url FROM headlines")}
        require(saved_wire == wire, "Saved Wire identities do not match the built snapshot.")
        for collection, table, key in (
            ("findings", "findings", "finding_id"),
            ("watchlist", "watchlist", "watch_id"),
            ("foundationalTools", "foundational_tools", "tool_id"),
        ):
            # SQL names are the fixed constants above, never supplied by feeds.
            saved = {row[0] for row in conn.execute("SELECT %s FROM %s" % (key, table))}
            actual = exact_ids(data[collection], key, "A saved collection contains missing or duplicate identities.")
            require(saved == actual, "Saved collection identities do not match the built snapshot.")



def report_links(site, records, key):
    for record in records:
        link = record.get(key)
        if link == "":
            continue  # A report may intentionally be unavailable or have aged out.
        require(isinstance(link, str) and link.startswith("reports/") and link.endswith(".md"),
                "A report link is malformed.")
        name = link[len("reports/"):-len(".md")]
        require(run_id_order(name) is not None, "A report link is malformed.")
        file = site / link
        require(regular(file) and file.stat().st_size > 0, "A linked report is missing or empty.")


def verify(site, state_dir=None):
    site = Path(site)
    require(site.is_dir() and not site.is_symlink(), "Site directory is missing or not regular.")
    html = site / "index.html"
    require(regular(html) and html.read_bytes() == (ROOT / "site/index.html").read_bytes(),
            "Dashboard HTML is missing or differs from the build source.")
    require(regular(site / ".nojekyll"), "The .nojekyll file is missing or not regular.")
    reports = site / "reports"
    require(reports.is_dir() and not reports.is_symlink(), "The reports directory is missing or not regular.")
    base = payload(site / "data.json")
    extra = payload(site / "wire-more.json")
    require(type(base.get("schema_version")) is int and base["schema_version"] == DATA_SCHEMA_VERSION,
            "The dashboard data schema does not match this code.")
    require(type(extra.get("schema_version")) is int and extra["schema_version"] == WIRE_SUPPLEMENT_VERSION,
            "The Wire supplement schema does not match this code.")
    for key in ("generated_at", "latest_run_id", "repository"):
        require(isinstance(base.get(key), str) and base[key] == extra.get(key),
                "The dashboard and Wire supplement have different snapshot identities.")
    generated = parse_ts(base["generated_at"])
    require(generated is not None and generated.tzinfo is not None and iso(generated) == base["generated_at"],
            "The snapshot generation time is invalid.")
    require(base["latest_run_id"] == "" or run_id_order(base["latest_run_id"]) is not None,
            "The latest saved scan identity is invalid.")
    require(base["repository"] == "" or REPOSITORY.fullmatch(base["repository"]) is not None,
            "The snapshot repository identity is invalid.")
    data = {key: rows(base, key) for key in COLLECTIONS}
    additional = rows(extra, "headlines")
    total = len(data["headlines"]) + len(additional)
    for key, expected in (("base_count", len(data["headlines"])), ("total_count", total)):
        require(type(extra.get(key)) is int and extra[key] == expected,
                "The Wire supplement counts do not match the actual collection sizes.")
    base_urls, extra_urls = wire_urls(data["headlines"]), wire_urls(additional)
    require(not (base_urls & extra_urls), "The Wire base and supplement repeat an exact URL.")
    if state_dir is not None:
        verify_saved_identities(state_dir, base_urls | extra_urls, data)
    report_links(site, data["summaries"], "link_to_report")
    report_links(site, data["scanHistory"], "report")
    return total


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("--state-dir", type=Path, help="Compare all exported identities to the working history (read-only).")
    args = parser.parse_args(argv)
    try:
        count = verify(args.site, args.state_dir)
    except SnapshotError as exc:
        print("Snapshot verification failed: %s" % exc, file=sys.stderr)
        return 1
    except (OSError, ValueError, OverflowError, sqlite3.Error):
        # Do not print untrusted paths or parser values.
        print("Snapshot verification failed: The built files could not be validated.", file=sys.stderr)
        return 1
    print("Verified snapshot: %d Wire headlines; dashboard and archive agree." % count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
