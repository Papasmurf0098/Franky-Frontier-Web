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
