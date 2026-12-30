"""Build the static site that GitHub Pages serves: the dashboard, data.json, and the reports."""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from .store import Store, split_wire
from .scan_history import run_id_order
from .timeutil import iso, now_utc

# Everything here is public, and Pages sites have a size limit, so old memos aren't kept forever.
MAX_REPORTS = 60
WIRE_SUPPLEMENT_VERSION = 2
REPOSITORY = re.compile(r"^[\w.-]+/[\w.-]+$")


def build_site(
    store: Store,
    site_source: Path,
    out_dir: Path,
    repository: str = "",
    now: Optional[datetime] = None,
    sources: Optional[List[Dict]] = None,
) -> Path:
    out_dir = Path(out_dir)
    if out_dir.exists():
        shutil.rmtree(str(out_dir))
    reports_out = out_dir / "reports"
    reports_out.mkdir(parents=True)

    shutil.copyfile(str(Path(site_source) / "index.html"), str(out_dir / "index.html"))
    # Tells GitHub Pages to serve these files as they are, with no Jekyll build.
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")

    published = set()
    # Same-second suffixes are numeric; malformed names and symlinks cannot
    # consume the bounded report budget or leak unrelated file contents.
    reports = [(run_id_order(path.stem), path) for path in store.reports_dir.glob("FF-*.md")
               if path.is_file() and not path.is_symlink()]
    valid = [(order, path) for order, path in reports if order is not None]
    for _, report in sorted(valid, key=lambda item: (item[0], item[1].name), reverse=True)[:MAX_REPORTS]:
        shutil.copyfile(str(report), str(reports_out / report.name))
        published.add("reports/%s" % report.name)

    # One store snapshot drives both files; no second read of the headlines.
    generated = now or now_utc()
    data = store.dashboard_data(include_all_headlines=True, observation_sources=sources, as_of=generated,
                                include_configured_sources=True)
    data["headlines"], older = split_wire(data["headlines"])
    for summary in data["summaries"]:
        if summary["link_to_report"] not in published:
            summary["link_to_report"] = ""
    for attempt in data["scanHistory"]:
        if attempt["report"] not in published:
            attempt["report"] = ""
    data["latest_run_id"] = store.latest_run_id() or ""
    data["generated_at"] = iso(generated)
    data["repository"] = repository if REPOSITORY.match(repository or "") else ""
    (out_dir / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # Only the rows omitted from data.json are transferred on demand.
    supplement = {
        "schema_version": WIRE_SUPPLEMENT_VERSION,
        "generated_at": data["generated_at"],
        "latest_run_id": data["latest_run_id"],
        "repository": data["repository"],
        "base_count": len(data["headlines"]),
        "total_count": len(data["headlines"]) + len(older),
        "headlines": older,
    }
    (out_dir / "wire-more.json").write_text(json.dumps(supplement, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out_dir
