"""The most recent recorded attempt is inspectable without a background request."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class LatestSavedScanShortcut(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_latest_saved_attempt_not_the_most_recent_radar_memo(self):
        self.check("""
          const id="FF-2026-12-30-064508", old="FF-2026-12-29-234850";
          state.meta={latestRunId:id,generatedAt:"2026-12-30T06:54:47Z"};
          state.summaries=[{runId:old,status:"completed",headlinesCount:33,findingsCount:3}];
          state.scanHistory=[{runId:id,status:"completed",startedAt:"2026-12-30T06:45:08Z",
            finishedAt:"2026-12-30T06:45:54Z",newWire:7,newRadar:0,updatedRadar:0,watch:0,retainedWire:7,retainedRadar:0}];
          const markup=latestSavedWireMarkup();
          assert.match(markup,/7 retained Wire headlines/);
          assert.match(markup,/data-history-wire/);
          assert.match(markup,/runId=FF-2026-12-30-064508/);
          assert.match(markup,/scope=all/);
          assert.doesNotMatch(markup,/2026-12-29/);
          assert.match(describeLastScan(),/7 new headlines/);
          assert.match(describeLastScan(),/7 retained Wire headlines/);
        """)

    def test_unknown_quiet_and_interrupted_attempt_do_not_borrow_older_output(self):
        self.check("""
          const id="FF-2026-12-30-064508", old="FF-2026-12-29-234850";
          state.meta={latestRunId:id,generatedAt:"2026-12-30T06:54:47Z"};
          state.scanHistory=[{runId:id,status:"interrupted",startedAt:"2026-12-30T06:45:08Z",
            finishedAt:"",retainedWire:null,newWire:null,newRadar:null,updatedRadar:null,watch:null},
            {runId:old,status:"completed",retainedWire:12,newWire:12}];
          assert.match(latestSavedWireMarkup(),/retained Wire count unavailable/i);
          assert.doesNotMatch(latestSavedWireMarkup(),/href|12 retained/);
          state.scanHistory[0].retainedWire=0;
          assert.match(latestSavedWireMarkup(),/No retained Wire/i);
          assert.doesNotMatch(latestSavedWireMarkup(),/href/);
          state.scanHistory[0].retainedWire=2;
          assert.match(latestSavedWireMarkup(),/2 retained Wire headlines/);
          state.scanHistory.shift();
          assert.match(latestSavedWireMarkup(),/latest saved attempt unavailable/i);
          assert.doesNotMatch(latestSavedWireMarkup(),/href|12 retained/);
          state.scanHistory=null;
          assert.match(latestSavedWireMarkup(),/history unavailable/i);
        """)

    def test_recorded_new_count_is_distinct_from_retained_count(self):
        self.check("""
          const id="FF-2026-12-30-064508";
          state.meta={latestRunId:id};
          state.scanHistory=[{runId:id,retainedWire:1,newWire:7}];
          const html=latestSavedWireMarkup();
          assert.match(html,/1 retained Wire headline</);
          assert.match(html,/7 originally recorded/);
          assert.doesNotMatch(html,/7 retained/);
        """)
