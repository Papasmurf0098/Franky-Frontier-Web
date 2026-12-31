"""Markdown memo for a run, using the six sections from the original Franky report."""

from __future__ import annotations

from typing import Dict, List, Optional


def memo_takeaway(highlights: List[Dict], wire_count: int, watch_count: int,
                   incomplete: bool = False) -> str:
    """A quiet Radar does not mean the Wire or Watchlist was quiet."""
    if highlights:
        return "%s (%s)" % (highlights[0]["headline"], highlights[0]["source_name"])
    text = ("No new or updated Radar findings recorded. %d new Wire headline%s; "
            "%d new Watchlist item%s." % (wire_count, "" if wire_count == 1 else "s",
                                          watch_count, "" if watch_count == 1 else "s"))
    return text + (" Coverage incomplete." if incomplete else "")


def _bullets(lines: List[str], empty: str) -> List[str]:
    return ["- %s" % line for line in lines] or ["- %s" % empty]


def render_report(run: Dict, findings: List[Dict], watch_items: List[Dict], failed_sources: List[Dict], paused_sources: Optional[List[Dict]] = None,
                  partial_sources: Optional[List[Dict]] = None) -> str:
    uses: List[str] = []
    for finding in findings:
        use = finding.get("at_home_use")
        if use and use not in uses:
            uses.append(use)
    opportunities = [
        "%s: %s" % (f["headline"], f["at_home_use"])
        for f in findings
        if f.get("priority") == "High"
    ]
    confidence = (
        "Rule-based scoring, not an editor. Tier 1 is the company's own channel, Tier 2 is a "
        "trusted vendor blog, and Tier 3 is a community source that anyone can post to. "
        "Check the source before acting on anything."
    )
    if failed_sources:
        names = ", ".join(s["name"] for s in failed_sources)
        confidence += " These sources could not be checked this run, so coverage is incomplete: %s." % names
    if partial_sources:
        names = ", ".join(s["name"] for s in partial_sources)
        confidence += " Partially read: %s. Coverage is incomplete." % names
    if paused_sources:
        names = ", ".join(s["name"] for s in paused_sources)
        confidence += " Paused after repeated failures and not checked: %s. Coverage is incomplete." % names

    parts = [
        "# Franky Frontier Report: %s" % run["run_id"],
        "",
        "Coverage: %s" % run["time_range"],
        "",
        "## Overall Summary",
        run["summary"],
        "",
        "## What's New Since Last Run",
        "Radar findings recorded below; Wire and Watchlist output are counted separately in the summary.",
        *_bullets(["%s [%s], from %s" % (f["headline"], f["priority"], f["source_name"]) for f in findings], "No new or updated Radar findings recorded."),
        "",
        "## Key Things to Watch Going Forward",
        *_bullets(["%s: %s" % (w["item_trend"], w["what_needs_confirmation"]) for w in watch_items], "Nothing added."),
        "",
        "## At-Home Uses",
        *_bullets(uses, "None this run."),
        "",
        "## Emerging Opportunities",
        *_bullets(opportunities, "No high-priority items this run."),
        "",
        "## Confidence / Notes",
        confidence,
        "",
        "## Findings",
    ]
    for finding in findings:
        parts.append(
            "- **[%s](%s)**: %s (%s)"
            % (finding["headline"], finding["source_url"], finding["summary"], finding["device_access_technical_barrier"])
        )
    if not findings:
        parts.append("- None.")
    return "\n".join(parts).strip() + "\n"
