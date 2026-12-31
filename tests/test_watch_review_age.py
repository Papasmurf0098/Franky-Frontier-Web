"""Saved Watchlist review age is an optional calendar-day discovery facet."""
import os
import shutil
import subprocess
import unittest
from .test_dashboard_logic import SCRIPT


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class WatchReviewAge(unittest.TestCase):
    def check(self, assertions):
        code = 'const assert = require("assert").strict; const document={getElementById:()=>null};\n'
        code += SCRIPT.replace("    init();", "") + "\n" + assertions
        for zone in ("America/New_York", "UTC"):
            with self.subTest(zone=zone):
                run = subprocess.run(["node", "-"], input=code, text=True, capture_output=True,
                                     timeout=10, env=dict(os.environ, TZ=zone))
                self.assertEqual(run.returncode, 0, run.stderr)

    def test_calendar_boundaries_and_invalid_or_future_dates(self):
        self.check("""
            state.asOf = Date.parse("2026-11-08T12:00:00Z");
            const age = lastReviewed => watchReviewAge({lastReviewed});
            assert.equal(age("2026-11-08"),0);
            assert.equal(age("2026-11-01"),7);
            assert.equal(age("2026-10-31"),8);
            assert.equal(age("2026-10-09"),30);
            assert.equal(age("2026-10-08"),31);
            for (const bad of ["", "2026-11-09", "2026-02-30", "2026-11-01T00:00:00Z", "2026-13-01"]) assert.equal(age(bad),null);
        """)

    def test_age_facet_counts_intersect_and_oldest_unknown_last(self):
        self.check("""
            state.asOf = Date.parse("2026-12-30T12:00:00Z");
            const rows=[
              {id:"a",item:"Alpha",category:"Momentum",lastReviewed:"2026-12-23",sourceUrl:"https://a.test/a"},
              {id:"b",item:"Alpha",category:"Momentum",lastReviewed:"2026-11-29",sourceUrl:"https://a.test/b"},
              {id:"c",item:"Alpha",category:"Confirmation Gap",lastReviewed:"2026-12-01"},
              {id:"d",item:"Beta",category:"Momentum",lastReviewed:"2026-11-15"},
              {id:"e",item:"Alpha",category:"Momentum",lastReviewed:"bad"}
            ];
            state.findingsByUrl=indexFindings([{id:"fa",sourceUrl:rows[0].sourceUrl}]);
            const out=selectWatchRows(rows,{query:"alpha",category:"Momentum",review:"older",radar:"unlinked",sort:"oldest-review"});
            assert.deepEqual(out.matches.map(x=>x.id),["b"]);
            assert.equal(out.linkedCount,0);assert.equal(out.unlinkedCount,1);
            assert.equal(out.categoryTotal,1);assert.equal(out.reviewCounts.get("older"),1);assert.equal(out.reviewCounts.get("unknown"),1);
            assert.deepEqual(selectWatchRows(rows,{sort:"oldest-review"}).matches.map(x=>x.id),["d","b","c","a","e"]);
            assert.deepEqual(selectWatchRows(rows,{review:"unknown"}).matches.map(x=>x.id),["e"]);
            assert.equal(selectWatchRows(rows,{review:"recent"}).matches.length,1);
        """)

    def test_review_age_labels_preserve_recorded_basis(self):
        self.check("""
            state.asOf=Date.parse("2026-12-30T12:00:00Z");
            assert.match(watchCard({item:"A",lastReviewed:"2026-11-29"}),/31 days ago/);
            assert.doesNotMatch(watchCard({item:"A",lastReviewed:"2027-02-30"}),/2027-02-30|days ago/);
            assert.match(watchCard({item:"A",lastReviewed:"2026-12-30"}),/today/);
        """)
