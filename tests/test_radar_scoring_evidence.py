"""First and last scoring identities are retained evidence, not source events."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class RadarScoringEvidence(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_scoring_identity_and_unknown_inconsistent_records(self):
        self.check("""
          const a="FF-2026-12-30-064508-9",b="FF-2026-12-30-064508-10";
          assert.deepEqual(scoringRunEvidence({firstRunId:a,runId:b}),{first:a,last:b,relation:"rescored"});
          assert.deepEqual(scoringRunEvidence({firstRunId:b,runId:b}),{first:b,last:b,relation:"same"});
          assert.deepEqual(scoringRunEvidence({firstRunId:b,runId:a}),{first:"",last:a,relation:"unknown"});
          assert.deepEqual(scoringRunEvidence({firstRunId:"FF-2026-02-30-000000",runId:b}),{first:"",last:b,relation:"unknown"});
          assert.deepEqual(scoringRunEvidence({firstRunId:a,runId:""}),{first:a,last:"",relation:"unknown"});
          assert.deepEqual(scoringRunEvidence({}),{first:"",last:"",relation:"unknown"});
          assert.equal(radarSinceGroup({firstRunId:b,runId:a},"FF-2026-12-29-000000"),"unknown");
        """)

    def test_detail_markup_and_exact_scan_navigation_are_scoped(self):
        self.check("""
          const a="FF-2026-12-24-110000",b="FF-2026-12-29-234850";
          state.scanHistory=[{runId:b,startedAt:"2026-12-29T23:48:50Z"}];
          const item={firstRunId:a,runId:b};
          const line=scoringRunMarkup(item);
          assert.match(line,/First scoring scan.*FF-2026-12-24-110000/);
          assert.match(line,/Last scoring scan.*FF-2026-12-29-234850/);
          assert.match(line,/rescor.*not.*source/i);
          assert.match(line,/data-scoring-run/);
          assert.match(line,/runId=FF-2026-12-29-234850/);
          assert.doesNotMatch(line,/runId=FF-2026-12-24/);
          assert.match(scoringRunMarkup({runId:b}),/First scoring scan.*Not recorded/);
          assert.doesNotMatch(scoringRunMarkup({firstRunId:a}),/data-scoring-run/);
          assert.doesNotMatch(scoringRunMarkup({firstRunId:"<script>",runId:"javascript:bad"}),/script|javascript/);
          assert.match(scoringRunMarkup({firstRunId:b,runId:b}),/Same recorded scan/);
        """)

    def test_comparison_and_shortlist_use_same_provenance_without_new_time_claim(self):
        self.check("""
          const a="FF-2026-12-24-110000",b="FF-2026-12-29-234850";
          const item={id:"a",headline:"A finding",sourceUrl:"https://x.test/a",sourceName:"A",score:20,breakdown:{},firstRunId:a,runId:b,date:"2026-12-01",priority:"High"};
          const cmp=compareCard(item);
          assert.match(cmp,/First scoring scan.*FF-2026-12-24-110000/);
          assert.match(cmp,/Last scoring scan.*FF-2026-12-29-234850/);
          const text=buildRadarShortlist([item]).text;
          assert.match(text,/First scoring scan: FF-2026-12-24-110000/);
          assert.match(text,/Last scoring scan: FF-2026-12-29-234850/);
          assert.doesNotMatch(text,/Published: 2026-12-29/);
          const unknown=buildRadarShortlist([{...item,firstRunId:"",runId:""}]).text;
          assert.doesNotMatch(unknown,/First scoring scan:/);
        """)
