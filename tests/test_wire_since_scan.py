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
          for(const hash of ["#radar?v=1&runId="+id+"&sinceRun="+id,"#wire?v=1&runId="+id+"&sinceRun="+id,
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

    def test_capture_chronology_uses_actual_timestamp_with_unknown_last(self):
        self.check("""
          const older={url:"https://x.test/a",runId:"FF-2026-12-30-064508",capturedAt:"2026-12-30T06:45:08Z",
                       publishedAt:"2026-12-30T06:40:00Z",date:"2026-12-30",when:100,laterObservedAt:"2026-12-31T04:00:00Z"};
          const later={url:"https://x.test/b",runId:"FF-2026-12-30-084508",capturedAt:"2026-12-30T08:45:08Z",
                       publishedAt:"2026-12-22T10:00:00Z",date:"2026-12-22",when:50};
          const unknown={url:"https://x.test/c",runId:"FF-2026-12-31-094508",capturedAt:"",publishedAt:"2026-12-31T04:00:00Z",when:200};
          const rows=[older,unknown,later];
          assert.deepEqual(wireDisplayRows(rows,false,true).map(x=>x.url),[later.url,older.url,unknown.url]);
          assert.deepEqual(rows.map(x=>x.url),[older.url,unknown.url,later.url]);
          assert.match(timelineStamp(later,false,true).date,/First captured:.*Dec 30/);
          assert.match(timelineStamp(later,false,true).label,/Captured/);
          assert.match(timelineStamp(later,false,false).date,/Dec 22/);
          assert.deepEqual(timelineStamp(unknown,false,true),{date:"Capture time unknown",label:"Capture time not recorded"});
          assert.match(timelineStamp(older,true,false).label,/Observed again/);
          assert.match(sourceEventContextLabel(later),/Source event:/);
          assert.match(sourceEventContextLabel({capturedAt:older.capturedAt}),/Source event date unknown/);
        """)

    def test_capture_order_share_requires_timeline_and_cutoff_and_history_defaults(self):
        self.check("""
          const id="FF-2026-12-29-234850";
          const shared=parseViewHash(makeSharedFragment("timeline",{sinceRun:id,scope:"all",observationOrder:"capture"})).shared;
          assert.deepEqual(shared,{sinceRun:id,scope:"all",observationOrder:"capture"});
          for(const h of ["#wire?v=1&sinceRun="+id+"&observationOrder=capture","#timeline?v=1&observationOrder=capture",
             "#timeline?v=1&runId="+id+"&observationOrder=capture","#timeline?v=1&sinceRun="+id+"&observationOrder=latest"])
            assert.equal(parseViewHash(h).invalidView,true);
          assert.ok(parseViewHash("#timeline?v=1&observed=1&observationOrder=latest").shared);
          const row={runId:id,status:"completed",coverage:null,attention:{},retainedWire:33,retainedRadar:0};
          state.scanHistory=[{...row,runId:"FF-2026-12-30-064508"},row];
          assert.match(scanHistoryCard(row),/sinceRun=.*observationOrder=capture/);
          assert.equal(wireOrderChoices(true,true).map(x=>x[1]).join(","),"event,capture,latest");
          assert.equal(wireOrderChoices(true,false).map(x=>x[1]).join(","),"event,capture");
          assert.equal(wireOrderChoices(false,true).map(x=>x[1]).join(","),"event,latest");
        """)

    def test_order_control_accepts_capture_only_when_cutoff_timeline_available(self):
        self.check("""
          assert.equal(selectWireOrder("capture",true,false),"capture");
          assert.equal(selectWireOrder("capture",false,true),"event");
          assert.equal(selectWireOrder("latest",true,true),"latest");
          assert.equal(selectWireOrder("latest",true,false),"event");
          assert.equal(selectWireOrder("invalid",true,true),"event");
        """)
