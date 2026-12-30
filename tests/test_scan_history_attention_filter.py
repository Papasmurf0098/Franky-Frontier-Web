"""Saved scan attention filtering uses recorded names, never inferred failures."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class ScanHistoryAttentionFilter(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_names_are_exact_deduplicated_and_count_only_recorded_attention(self):
        self.check("""
          const mk=(id,trigger,attention,coverage={failed:2,paused:1,unknown:1})=>({runId:id,trigger,status:"completed",coverage,attention,newWire:0,newRadar:0,updatedRadar:0,watch:0});
          const rows=[
            mk("a","schedule",{failed:["A","A plus","A"],paused:["A"],unknown:["B"]}),
            mk("b","push",{failed:["A plus"],paused:["B"]}),
            mk("c","schedule",{failed:["A"]},null),
            mk("d","schedule",{read:["A"],not_due:["A"]},{failed:0,paused:0,unknown:0})
          ];
          assert.deepEqual([...scanAttentionNameCounts(rows)],[["A",1],["A plus",2],["B",2]]);
          assert.deepEqual(scanAttentionBuckets(rows[0],"A"),["failed","paused"]);
          assert.deepEqual(scanAttentionBuckets(rows[0],"a"),[]);
          assert.deepEqual(scanAttentionBuckets(rows[2],"A"),[]);
          assert.deepEqual(selectScanHistory(rows,"","","","A").map(x=>x.runId),["a"]);
          assert.deepEqual(selectScanHistory(rows,"","","push","A").map(x=>x.runId),[]);
          assert.deepEqual(selectScanHistory(rows,"","","push","B").map(x=>x.runId),["b"]);
          assert.deepEqual(selectScanHistory(rows,"","","","missing"),[]);
          const choices=scanAttentionChoices(rows,selectScanHistory(rows,"","","push"),"A");
          assert.deepEqual(choices.find(x=>x[1]==="A"),["A (0)","A"]);
          assert.deepEqual(choices.find(x=>x[1]==="B"),["B (1)","B"]);
          assert.deepEqual(scanAttentionChoices(rows,rows,"retired").at(-1),["retired (not named in retained attempts)","retired"]);
        """)

    def test_scope_labels_and_source_action_make_partial_name_match_clear(self):
        self.check("""
          const row={runId:"FF-2026-12-29-234850",trigger:"schedule",status:"completed",coverage:{total:5,failed:2,paused:1},attention:{failed:["A","A plus"],paused:["A"]},newWire:0,newRadar:0,updatedRadar:0,watch:0};
          state.scanHistory=[row];state.sources=[{name:"A",status:"circuit_open"},{name:"A plus",status:"ok"}];
          const card=scanHistoryCard(row,"A");
          assert.match(card,/Recorded name: A.*Could not read.*Failure cooldown/);
          assert.match(card,/name only|recorded name/i);
          assert.doesNotMatch(scanHistoryCard(row,"B"),/Recorded name: B/);
          assert.match(sourceCard(state.sources[0],0),/data-source-attention="A"/);
          assert.match(sourceCard(state.sources[0],0),/1 saved attempt naming this source/);
          assert.doesNotMatch(sourceCard({name:"A other",status:"ok"},0),/data-source-attention/);
          state.scanHistory=null;
          assert.doesNotMatch(sourceCard(state.sources[0],0),/data-source-attention/);
          assert.deepEqual(scanAttentionChoices(null,[],"").map(x=>x[1]),[""]);
        """)

    def test_reset_scan_controls_leaves_source_health_and_other_views_unchanged(self):
        self.check("""
          const controls=Object.fromEntries(["scanHistoryOutput","scanHistoryStatus","scanHistoryTrigger"].map(id=>[id,{value:"active"}]));
          document.getElementById=id=>controls[id];
          state.scanHistorySource="A";
          state.scanHistoryShown=100;
          state.sourceHealthQuery="other";
          state.toolQuery="local";
          assert.equal(hasScanHistoryFilters(),true);
          resetScanHistoryFilters();
          assert.deepEqual(Object.values(controls).map(x=>x.value),["","",""]);
          assert.equal(state.scanHistorySource,"");
          assert.equal(state.scanHistoryShown,SCAN_HISTORY_STEP);
          assert.equal(hasScanHistoryFilters(),false);
          assert.equal(state.sourceHealthQuery,"other");
          assert.equal(state.toolQuery,"local");
        """)
