"""Legacy quiet Radar memo text may not erase other recorded outputs."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class MemoOutputUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_legacy_fallback_uses_strict_structured_counts_without_rewriting_other_text(self):
        self.check(r"""
          const run={runId:"FF-2026-12-30-064508",topTakeaway:"Nothing new since the last scan.",findingsCount:0,updatedCount:0,headlinesCount:7,watchCount:0,status:"completed"};
          assert.match(memoTakeaway(run),/No new or updated Radar findings recorded/);
          assert.match(memoTakeaway(run),/7 new Wire headlines/);
          assert.match(memoTakeaway(run),/0 new Watchlist items/);
          assert.doesNotMatch(memoTakeaway(run),/Nothing new/);
          assert.match(memoTakeaway({...run,headlinesCount:49,watchCount:1}),/49 new Wire headlines; 1 new Watchlist item/);
          const unknown=memoTakeaway({...run,findingsCount:"",updatedCount:null,headlinesCount:"7",watchCount:undefined});
          assert.match(unknown,/Radar new count not recorded/);
          assert.match(unknown,/Wire count not recorded/);
          assert.doesNotMatch(unknown,/No new or updated Radar/);
          assert.equal(memoTakeaway({...run,topTakeaway:"A documented model launch"}),"A documented model launch");
          assert.match(memoTakeaway({...run,findingsCount:2,updatedCount:1}),/2 new Radar findings; 1 updated Radar finding/);
        """)

    def test_memo_facts_coverage_and_report_identity(self):
        self.check(r"""
          const id="FF-2026-12-30-064508", run={runId:id,topTakeaway:"Nothing new since the last scan.",findingsCount:0,updatedCount:0,headlinesCount:7,watchCount:0,status:"completed",link:"reports/"+id+".md"};
          const attempt={runId:id,status:"completed",coverage:{read:16,unchanged:5,not_due:47,paused:1,unknown:0,failed:0}};
          const html=memoMarkup(run,attempt);
          assert.match(html,/New Wire<\/dt><dd>7/);
          assert.match(html,/Radar new \/ updated<\/dt><dd>0 new · 0 updated/);
          assert.match(html,/Watchlist added<\/dt><dd>0/);
          assert.match(html,/Coverage incomplete or uncertain.*1 failure cooldown/);
          assert.doesNotMatch(memoCoverageNote(run,{...attempt,coverage:{read:1,not_due:47,paused:0}}),/incomplete/);
          assert.match(memoCoverageNote({...run,status:"offline"},null),/offline|incomplete/i);
          assert.match(memoMarkup({...run,findingsCount:"",updatedCount:null,headlinesCount:"7",watchCount:undefined},null),/New Wire<\/dt><dd>Not recorded/);
          assert.match(html,/href="reports\/FF-2026-12-30-064508\.md"/);
          assert.doesNotMatch(memoMarkup({...run,link:"reports/../../other"},attempt),/href=/);
          assert.doesNotMatch(memoMarkup({...run,link:"reports/FF-2026-12-29-064508.md"},attempt),/href=/);
        """)

    def test_newest_saved_scan_does_not_hide_earlier_useful_memo(self):
        self.check(r"""
          const latest="FF-2026-12-30-064508",older="FF-2026-12-29-234850";
          state.meta.latestRunId=latest;
          state.summaries=[
            {runId:latest,findingsCount:0,updatedCount:0,headlinesCount:7,watchCount:0,status:"completed",topTakeaway:"Nothing new since the last scan."},
            {runId:older,findingsCount:3,updatedCount:0,headlinesCount:33,watchCount:1,status:"completed",topTakeaway:"A useful earlier lead"}];
          state.scanHistory=[{runId:latest,status:"completed",newWire:7,newRadar:0,updatedRadar:0,watch:0,retainedWire:7,coverage:{read:16,paused:1,not_due:47}}];
          const context=memoLatestContext(older);
          assert.match(context,/Latest saved scan/);
          assert.match(context,/7 new Wire headlines/);
          assert.match(context,/1 failure cooldown/);
          assert.match(context,/Earlier Radar \/ Watchlist memo/);
          assert.match(context,/data-history-wire/);
          assert.equal(memoLatestContext(latest),"");
          state.summaries=[state.summaries[1]];
          assert.match(memoLatestContext(older),/7 new Wire headlines/);
          assert.doesNotMatch(memoLatestContext(""),/Earlier Radar/);
          state.scanHistory=null;state.meta.latestRunId="";
          assert.equal(memoLatestContext(older),"");
        """)
