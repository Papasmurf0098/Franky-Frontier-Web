"""Radar catch-up uses retained last scoring runs and recorded first scoring runs."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class RadarSinceScan(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_cutoff_numeric_and_strict_first_scoring_classification(self):
        self.check("""
          const base="FF-2026-12-30-064508", cutoff=base+"-10", before=base+"-9", after=base+"-11",
            next="FF-2026-12-30-070000";
          const rows=normalizeFindings([
            {finding_id:"new",run_id:after,first_run_id:after,source_name:"A"},
            {finding_id:"updated",run_id:next,first_run_id:before,source_name:"B"},
            {finding_id:"equalFirst",run_id:next,first_run_id:cutoff,source_name:"A"},
            {finding_id:"missingFirst",run_id:next,source_name:"A"},
            {finding_id:"badFirst",run_id:after,first_run_id:"FF-2026-02-30-000000",source_name:"A"},
            {finding_id:"futureFirst",run_id:after,first_run_id:next,source_name:"A"},
            {finding_id:"equalLast",run_id:cutoff,first_run_id:before},
            {finding_id:"before",run_id:before,first_run_id:before},
            {finding_id:"missingLast",first_run_id:next},
            {finding_id:"badLast",run_id:"FF-2026-13-01-000000",first_run_id:next}
          ]);
          assert.equal(rows[0].firstRunId,after);
          assert.deepEqual(rows.filter(x=>radarScoredAfter(x,cutoff)).map(x=>x.id),["new","updated","equalFirst","missingFirst","badFirst","futureFirst"]);
          assert.deepEqual(radarSinceCounts(rows,cutoff),{total:6,new:1,older:2,unknown:3,excluded:2});
          assert.equal(radarScoredAfter(rows[0],"FF-2026-02-30-000000"),false);
          state.filters.sinceRun=cutoff;
          assert.equal(isFilteringRadar(),true);
          assert.deepEqual(selectRadarRows(rows,next).matches.map(x=>x.id),["new","updated","equalFirst","missingFirst","badFirst","futureFirst"]);
          state.filters.source="B";
          assert.deepEqual(selectRadarRows(rows,next).matches.map(x=>x.id),["updated"]);
          assert.match(activeRadarFacets().find(x=>x.key==="sinceRun").label,/scored after/i);
        """)

    def test_shared_cutoff_and_exact_scan_are_exclusive(self):
        self.check("""
          const id="FF-2026-12-25-185245";
          assert.deepEqual(parseViewHash(makeSharedFragment("radar",{sinceRun:id,source:"A",sort:"home"})).shared,{sinceRun:id,source:"A",sort:"home"});
          assert.equal(parseViewHash("#radar?v=1&sinceRun="+id+"&runId="+id).invalidView,true);
          assert.equal(parseViewHash("#radar?v=1&sinceRun=FF-2026-02-30-010203").invalidView,true);
          assert.equal(parseViewHash("#radar?v=1&sinceRun="+id+"&observationOrder=capture").invalidView,true);
          assert.equal(quickViewFilters("mac").sinceRun,"");
        """)

    def test_history_count_is_based_on_retained_radar_not_attempt_output(self):
        self.check("""
          const id="FF-2026-12-25-185245", after="FF-2026-12-26-010000";
          const row={runId:id,status:"completed",coverage:null,attention:{},retainedWire:2,retainedRadar:5,newRadar:99};
          state.scanHistory=[{...row,runId:after},row];
          state.findings=[{runId:after,firstRunId:id},{runId:after,firstRunId:after},{runId:id,firstRunId:id}];
          assert.match(scanHistoryCard(row),/data-history-radar-since/);
          assert.match(scanHistoryCard(row),/2 retained findings scored after/);
          assert.doesNotMatch(scanHistoryCard(state.scanHistory[0]),/data-history-radar-since/);
          const note=radarSinceNote(id,state.findings,state.findings);
          assert.match(note,/1 first scored after/);
          assert.match(note,/1 older rescored/);
          assert.doesNotMatch(note,/not listed/);
          state.scanHistory=[];
          assert.match(radarSinceNote(id,state.findings,state.findings),/not listed/);
          assert.match(radarSinceNote(id,[state.findings[0]],state.findings),/0 first scored after.*1 older rescored/);
        """)

    def test_scoring_group_is_explicit_and_preserves_other_filters(self):
        self.check("""
          const id="FF-2026-12-25-185245", later="FF-2026-12-26-000000";
          const rows=[
            {id:"a",runId:later,firstRunId:later,sourceName:"A"},
            {id:"b",runId:later,firstRunId:id,sourceName:"A"},
            {id:"c",runId:later,firstRunId:"",sourceName:"A"},
            {id:"d",runId:later,firstRunId:id,sourceName:"B"},
            {id:"e",runId:id,firstRunId:id,sourceName:"A"}
          ];
          Object.assign(state.filters,{sinceRun:id,sinceGroup:"older",source:"A"});
          assert.deepEqual(selectRadarRows(rows,later).matches.map(x=>x.id),["b"]);
          assert.deepEqual(radarSinceGroupCounts(rows,later),{total:3,new:1,older:1,unknown:1,excluded:0});
          assert.equal(state.filters.sinceGroup,"older");
          assert.equal(state.filters.source,"A");
          assert.equal(radarSinceGroup(rows[4],id),"");
          assert.match(activeRadarFacets().find(x=>x.key==="sinceGroup").label,/older rescored/i);
          assert.deepEqual(parseViewHash(makeSharedFragment("radar",{sinceRun:id,sinceGroup:"older"})).shared,{sinceRun:id,sinceGroup:"older"});
          assert.equal(parseViewHash("#radar?v=1&sinceGroup=older").invalidView,true);
          assert.equal(parseViewHash("#radar?v=1&sinceRun="+id+"&sinceGroup=other").invalidView,true);
          assert.equal(quickViewFilters("mac").sinceGroup,"");
        """)
