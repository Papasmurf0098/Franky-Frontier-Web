"""Exercise the shipped JavaScript when Node is available. No package install or network."""

import os
import shutil
import subprocess
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "site" / "index.html").read_text(encoding="utf-8")
SCRIPT = HTML.split("<script>", 1)[1].split("</script>", 1)[0]


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class DashboardLogic(unittest.TestCase):
    def check(self, assertions):
        # Parse the entire script but leave the browser's startup and fetch to browser tests.
        self.assertIn("    init();", SCRIPT)
        code = 'const assert = require("assert").strict;\nconst document = { getElementById: () => null };\n'
        code += SCRIPT.replace("    init();", "") + "\n" + assertions
        result = subprocess.run(
            ["node", "-"], input=code, capture_output=True, text=True, timeout=10,
            env=dict(os.environ, TZ="America/New_York"),
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_hourly_chart_matches_drill_down_at_boundaries(self):
        self.check("""
            state.asOf = Date.parse("2026-11-03T12:15:00Z");
            const rows = normalizeHeadlines([
              {published_at: "2026-11-02T12:15:00Z"},
              {published_at: "2026-11-02T13:15:00Z"},
              {published_at: "2026-11-03T12:15:00Z"},
              {published_at: "2026-11-03T12:15:01Z"},
              {date: "2026-11-03"},
              {captured_at: "2026-11-03T10:00:00Z"}
            ]);
            const counts = activityRanges(1).map(range => rows.filter(r => inRange(r, range)).length);
            assert.deepEqual(counts, [1, 1, ...Array(21).fill(0), 1]);
            assert.deepEqual(bucketCounts(rows, 24, HOUR_MS), counts);
            assert.equal(rows.filter(inLastDay).length, 5);
            assert.equal(rows.filter(r => inRange(r, periodRange(1))).length, 5);
            assert.match(fixedLabel(rows.find(r => r.capturedAt)), /^Seen /);
        """)

    def test_daily_ranges_follow_local_calendar_across_daylight_saving(self):
        self.check("""
            state.asOf = Date.parse("2026-11-03T12:15:00Z");
            const days = activityRanges(7);
            assert.equal(days.length, 7);
            assert.equal(days[4].end - days[4].start, 25 * HOUR_MS);
            assert.equal(activityRanges(30).length, 30);
            const rows = normalizeHeadlines([
              {date: "2026-11-01"},
              {published_at: "2026-11-01T01:30:00-04:00"},
              {published_at: "2026-11-01T01:30:00-05:00"},
              {published_at: "2026-11-02T00:00:00-05:00"}
            ]);
            assert.deepEqual(days.map(day => rows.filter(r => inRange(r, day)).length), [0,0,0,0,3,1,0]);
        """)

    def test_radar_details_escape_feed_text_and_reject_non_web_links(self):
        self.check("""
            let html;
            document.getElementById = () => ({set innerHTML(v) {html = v}, showModal() {}});
            const [item] = normalizeFindings([{
              headline: "<script>untrusted</script>", summary: "<img src=x>",
              source_url: "javascript:alert(1)", score: 4.25,
              score_breakdown: {trust: 4, solo: "<script>"}
            }]);
            showFinding(item);
            assert.ok(html.includes("&lt;script&gt;untrusted"));
            assert.ok(html.includes("4.25") && html.includes("4 / 5"));
            assert.ok(!/<script|<img|href=/.test(html));
        """)

    def test_radar_match_requires_same_web_url(self):
        self.check("""
            const items = normalizeFindings([
              {headline:"An announcement", source_url:"https://example.com/a", finding_id:"1"},
              {headline:"An announcement", source_url:"javascript:alert(1)", finding_id:"2"},
              {headline:"An announcement", source_url:"", finding_id:"3"}
            ]);
            state.findingsByUrl = indexFindings(items);
            assert.equal(state.findingsByUrl.size, 1);
            assert.ok(wireScore({url:"https://example.com/a"}).includes('data-finding="1"'));
            assert.equal(wireScore({url:"https://example.com/b", headline:"An announcement"}), "");
            assert.equal(wireScore({url:"javascript:alert(1)"}), "");
        """)

    def test_timeline_uses_local_day_and_identifies_missing_times(self):
        self.check("""
            const [item] = normalizeHeadlines([{published_at:"2026-11-03T03:00:00Z"}]);
            const day = timelineStamp({date:"2026-11-02"});
            assert.equal(timelineStamp(item).date, day.date);
            assert.equal(day.label, "Time unknown");
            assert.equal(timelineStamp({}).date, "Date unknown");
            const seen = timelineStamp({capturedAt:"2026-11-03T03:00:00Z"});
            assert.equal(seen.date, day.date);
            assert.match(seen.label, /^Seen /);
        """)

    def test_search_supports_unordered_terms_and_exact_phrases(self):
        self.check("""
            const item = {headline:"New image model", sourceName:"Example News", summary:"Local release"};
            state.filters.search = 'example "image model" new';
            assert.ok(matchesSearch(item));
            state.filters.search = 'Example "new model"';
            assert.ok(!matchesSearch(item));
            state.filters.search = 'model EXAMPLE local';
            assert.ok(matchesSearch(item));
            assert.ok(matchesFilters({...item, access: "Both | Code"}, ""));
            state.filters.search = 'missing';
            assert.ok(!matchesSearch(item));
        """)

    def test_radar_device_barrier_and_category_can_be_combined(self):
        self.check("""
            const rows = [
              {id:"1", access:"Both | No-code", category:"Automation / Workflow Updates"},
              {id:"2", access:"Laptop | Code", category:"Automation / Workflow Updates"},
              {id:"3", access:"Phone | No-code", category:"Automation / Workflow Updates"},
              {id:"4", access:"Laptop | No-code", category:"Local Models"},
              {id:"5", access:"Laptop | Low-code", category:"Automation / Workflow Updates"}
            ];
            state.filters.access = "Laptop";
            state.filters.barrier = "No-code";
            state.filters.category = "Automation / Workflow Updates";
            assert.deepEqual(rows.filter(r => matchesFilters(r, "")).map(r=>r.id), ["1"]);
            state.filters.category = "";
            assert.deepEqual(rows.filter(r => matchesFilters(r, "")).map(r=>r.id), ["1","4"]);
            state.filters.barrier = "Code";
            assert.deepEqual(rows.filter(r => matchesFilters(r, "")).map(r=>r.id), ["2"]);
            state.filters.access = "";
            state.filters.barrier = "";
            state.filters.category = "Local Models";
            assert.ok(isFilteringRadar());
            state.filters.category = "";
            state.filters.barrier = "Low-code";
            assert.ok(isFilteringRadar());
        """)

    def test_latest_findings_view_ignores_watchlist_only_and_quiet_scans(self):
        self.check("""
            state.findings = [{runId:"2026-11-01"}, {runId:"2026-11-03"}, {runId:"2026-11-02"}];
            state.summaries = [{runId:"2026-11-05", findingsCount:0}, {runId:"2026-11-04", watchCount:1}];
            state.watchlist = [{runId:"2026-11-04"}];
            assert.equal(getLatestFindingRunId(), "2026-11-03");
            assert.equal(getLatestRunId(), "2026-11-04");
            state.filters.view = "latest";
            assert.deepEqual(state.findings.filter(r => matchesFilters(r,getLatestFindingRunId())).map(r=>r.runId),
                             ["2026-11-03"]);
            state.findings = [];
            assert.equal(getLatestFindingRunId(), "");
        """)

    def test_source_health_distinguishes_unchanged_failed_and_unchecked(self):
        self.check("""
            const rows = ["ok","not_modified","circuit_open","error","offline","not_checked","constructor"]
                         .map(status => ({status}));
            assert.deepEqual(sourceHealthCounts(rows), {read:1, unchanged:1, attention:5});
            assert.equal(sourceInfo({status:"constructor"}).tone, "warn");
            assert.equal(sourceInfo({status:"not_checked"}).label, "Not checked");
        """)

    def test_unhealthy_source_card_explains_recency_failure_count_and_safe_text(self):
        self.check("""
            const source = {name:"<img src=x>", status:"circuit_open", last_checked:"2026-11-03T10:00:00Z",
                            last_success:"2026-10-01T12:00:00Z", consecutive_failures:24,
                            circuit_open_until:"2026-11-04T11:00:00Z", detail:"<script>bad</script>"};
            const html = sourceCard(source, 3);
            assert.match(html, /Last successful check:/);
            assert.match(html, /24 consecutive failures/);
            assert.match(html, /2026-10-01T12:00:00Z/);
            assert.match(html, /3 on the wire/);
            assert.ok(!/<img|<script/.test(html));
            assert.ok(html.includes("&lt;script&gt;"));
            assert.match(sourceCard({name:"New source",status:"not_checked"},0), /No successful check recorded/);
            assert.doesNotMatch(sourceCard({name:"Healthy",status:"ok",consecutive_failures:0},0), /consecutive failures/);
        """)

    def test_category_filter_retains_selection_on_refresh_and_clears_missing_value(self):
        self.check("""
            globalThis.Option = function(label,value){ this.label=label; this.value=value; };
            const selector = {value:"", options:[], replaceChildren(...opts){this.options=opts;}};
            els.categoryFilter = selector;
            state.findings = [{category:"Local Models"},{category:"Local Models"},{category:"<unsafe>"}];
            state.filters.category = "Local Models";
            populateCategoryFilter();
            assert.deepEqual(selector.options.map(o=>o.value),["","<unsafe>","Local Models"]);
            assert.equal(selector.value,"Local Models");
            state.findings = [{category:"Other"}];
            populateCategoryFilter();
            assert.equal(selector.value,"");
            assert.equal(state.filters.category,"");
        """)
