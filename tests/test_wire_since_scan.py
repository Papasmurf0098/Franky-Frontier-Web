"""Catch-up filters use first capture run IDs rather than publication or later observation."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class WireSinceScan(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_strict_numeric_capture_boundary_combines_with_other_wire_filters(self):
        self.check("""
          const base="FF-2026-12-30-064508", early=base+"-9", cutoff=base+"-10", later=base+"-11",
                next="FF-2026-12-30-070000";
          const rows=[
            {url:"https://x.test/early",runId:early,date:"2026-12-30",laterObservedAt:"2026-12-31T00:00:00Z",desk:"Labs",sourceName:"A"},
            {url:"https://x.test/cut",runId:cutoff,desk:"Labs",sourceName:"A"},
            {url:"https://x.test/late",runId:later,date:"2026-12-01",desk:"Labs",sourceName:"A"},
            {url:"https://x.test/next",runId:next,desk:"Builders",sourceName:"B"},
            {url:"https://x.test/unknown",runId:"",desk:"Labs",sourceName:"A"},
            {url:"https://x.test/bad",runId:"FF-2026-99-99-999999",desk:"Labs",sourceName:"A"}
          ];
          const out=selectWireRows(rows,{sinceRun:cutoff});
          assert.deepEqual(out.pool.map(x=>x.url),[rows[2].url,rows[3].url]);
          assert.equal(out.sourceCounts.get("A"),1);assert.equal(out.sourceCounts.get("B"),1);
          assert.deepEqual(selectWireRows(rows,{sinceRun:cutoff,source:"A",desk:"Labs"}).pool.map(x=>x.url),[rows[2].url]);
          assert.equal(selectWireRows(rows,{sinceRun:"FF-2026-99-99-999999"}).pool.length,0);
          assert.deepEqual(selectWireRows(rows,{runId:early}).pool.map(x=>x.url),[rows[0].url]);
        """)

    def test_share_ids_are_semantic_and_mutually_exclusive(self):
        self.check("""
          const id="FF-2026-12-29-234850";
          assert.equal(scanRunId(id),id);
          for(const bad of ["FF-2026-02-30-120000","FF-2026-12-31-240000","FF-2026-12-31-006100","FF-2026-12-31-120061"])
            assert.equal(scanRunId(bad),"");
          const shared=parseViewHash(makeSharedFragment("timeline",{sinceRun:id,scope:"all",source:"A"})).shared;
          assert.deepEqual(shared,{sinceRun:id,scope:"all",source:"A"});
          for(const hash of ["#radar?v=1&sinceRun="+id,"#wire?v=1&runId="+id+"&sinceRun="+id,
             "#timeline?v=1&sinceRun=FF-2026-02-30-100000","#wire?v=1&runId=FF-2026-12-01-240000"])
            assert.equal(parseViewHash(hash).invalidView,true);
        """)

    def test_history_links_and_missing_cutoff_are_explicit(self):
        self.check("""
          const prior="FF-2026-12-29-234850",latest="FF-2026-12-30-064508";
          const row={runId:prior,status:"completed",trigger:"schedule",startedAt:"2026-12-29T23:48:50Z",
            finishedAt:"",duration:null,newWire:33,newRadar:0,updatedRadar:0,watch:0,retainedWire:33,retainedRadar:0,coverage:null,attention:{},report:""};
          state.scanHistory=[{...row,runId:latest,retainedWire:7},row];
          assert.match(scanHistoryCard(row),/data-history-wire-since/);
          assert.match(scanHistoryCard(row),/sinceRun=FF-2026-12-29-234850/);
          assert.match(scanHistoryCard(row),/scope=all/);
          assert.doesNotMatch(scanHistoryCard(state.scanHistory[0]),/data-history-wire-since/);
          assert.doesNotMatch(wireSinceNote(prior,false,0),/not listed/i);
          assert.match(wireSinceNote(prior,false,0),/first captured after/i);
          assert.match(wireSinceNote(prior,false,0),/latest view/i);
          state.scanHistory=[];
          assert.match(wireSinceNote(prior,true,2),/not listed/i);
          assert.match(wireSinceNote(prior,true,2),/2.*valid capture/i);
          assert.match(wireSinceNote(prior,true,0),/Full retained Wire/i);
        """)
