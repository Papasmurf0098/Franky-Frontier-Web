"""Separate bounded history of actual saved scan attempts, not Actions jobs."""
import json
import shutil
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from franky.site import build_site
from franky.timeutil import iso
from . import test_dashboard_logic as dashboard
from .helpers import FIXED_NOW,temp_store

BASE=Path(__file__).resolve().parents[1]

def run_row(conn, ident, started, *, trigger="schedule", status="completed", wire=0, findings=0, updated=0, watch=0, sources=None, report=None, finish=True):
    conn.execute("""INSERT INTO runs(run_id,trigger,status,started_at,finished_at,run_date,summary,top_takeaway,
                  num_headlines,num_findings,num_updated,num_watchlist_items,sources_json,report_name)
                  VALUES(?,?,?,?,?,?,?, ?,?,?,?,?,?,?)""",
                 (ident,trigger,status,iso(started),iso(started+timedelta(minutes=2)) if finish else None,
                  started.date().isoformat(),"raw memo content","raw takeaway",wire,findings,updated,watch,
                  json.dumps(sources) if sources is not None else None,report))

def sid(now):
    return "FF-"+now.strftime("%Y-%m-%d-%H%M%S")


class ScanHistoryPublication(unittest.TestCase):
    def test_recent_wire_only_runs_no_longer_disappear_without_changing_memos(self):
        store=temp_store(self)
        self.assertIsNone(store.latest_run_id())
        self.assertEqual(store.dashboard_data(as_of=FIXED_NOW)["scanHistory"],[])
        before=FIXED_NOW-timedelta(days=1)
        with store.transaction() as conn:
            run_row(conn,sid(before),before,findings=2,wire=9,sources=[{"name":"First","status":"ok"}])
            for i in range(57):
                start=before+timedelta(minutes=i+1)
                run_row(conn,sid(start),start,wire=i+1,sources=[{"name":"First","status":"ok"}])
            start=FIXED_NOW-timedelta(minutes=20)
            run_row(conn,sid(start),start,status="running",wire=0,finish=False)
        public=store.dashboard_data(as_of=FIXED_NOW)
        self.assertEqual(len(public["summaries"]),2)
        self.assertEqual(public["summaries"][1]["run_id"],sid(before))
        recent=public["scanHistory"]
        self.assertEqual(len(recent),50)
        self.assertEqual(recent[0]["new_wire"],57)
        self.assertEqual(recent[-1]["new_wire"],8)
        self.assertTrue(all(r["status"]!="running" for r in recent))
        self.assertTrue(all("raw memo" not in json.dumps(r) and "raw takeaway" not in json.dumps(r) for r in recent))
        self.assertEqual(recent[0]["coverage"]["read"],1)

    def test_checked_not_checked_and_unknown_are_distinct_no_raw_diagnostics(self):
        store=temp_store(self);start=FIXED_NOW-timedelta(hours=1)
        sources=[
            {"name":"Read","status":"ok","detail":"DO NOT EXPORT RAW DETAIL"},
            {"name":"Unchanged","status":"not_modified"},
            {"name":"Failed","status":"robots_blocked"},
            {"name":"Offline","status":"offline"},
            {"name":"Cadence","status":"not_due"},
            {"name":"Paused","status":"circuit_open"},
            {"name":"Server","status":"not_due","retry_deferred":True,"url":"https://private.test/path"},
            {"name":"Invalid","status":"not_due","timing_invalid":True},
            {"name":"Other","status":"future-status"}
        ]
        with store.transaction() as conn:
            run_row(conn,sid(start),start,wire=5,findings=1,status="completed_with_errors",sources=sources)
            conn.execute("INSERT INTO headlines(url,run_id,captured_at,headline,desk) VALUES('https://example.test/x',?,?,'Synthetic','Industry')",(sid(start),iso(start)))
            conn.execute("""INSERT INTO findings(finding_id,source_url,run_id,first_run_id,date,captured_at,headline,priority,score)
                          VALUES('f','https://example.test/y',?,?,'2026-11-04',?,'Synthetic','Medium',3)""",(sid(start),sid(start),iso(start)))
        row=store.dashboard_data(as_of=FIXED_NOW)["scanHistory"][0]
        self.assertEqual(row["coverage"],dict(total=9,read=1,partial=0,unchanged=1,failed=1,offline=1,not_due=1,paused=1,server_wait=1,invalid_timing=1,unknown=1))
        self.assertEqual(row["attention"]["failed"],["Failed"])
        self.assertEqual(row["attention"]["server_wait"],["Server"])
        self.assertEqual(row["retained_wire"],1);self.assertEqual(row["retained_radar"],1)
        self.assertEqual(row["new_wire"],5);self.assertEqual(row["new_radar"],1)
        self.assertNotIn("DO NOT EXPORT",json.dumps(row));self.assertNotIn("private.test",json.dumps(row))

    def test_old_invalid_and_interrupted_data_is_unknown_not_zero(self):
        store=temp_store(self);start=FIXED_NOW-timedelta(days=1)
        with store.transaction() as conn:
            run_row(conn,sid(start),start,status="interrupted",finish=False)
            run_row(conn,sid(start+timedelta(minutes=2)),start+timedelta(minutes=2),status="failed",sources=[{"name":"A","status":"error"}])
            run_row(conn,sid(start+timedelta(minutes=4)),start+timedelta(minutes=4),status="completed",wire=7)
            run_row(conn,sid(start+timedelta(minutes=6)),start+timedelta(minutes=6),status="completed",sources=[{"name":"A","status":"ok"},{"name":"A","status":"error"}])
            run_row(conn,sid(start+timedelta(minutes=8)),start+timedelta(minutes=8),status="completed")
            conn.execute("UPDATE runs SET sources_json='invalid',num_headlines=-1 WHERE run_id=?",(sid(start+timedelta(minutes=8)),))
        rows=store.dashboard_data(as_of=FIXED_NOW)["scanHistory"]
        self.assertIsNone(rows[0]["coverage"]);self.assertIsNone(rows[0]["new_wire"])
        self.assertIsNone(rows[1]["coverage"])
        self.assertEqual(rows[2]["new_wire"],7);self.assertIsNone(rows[2]["coverage"])
        self.assertEqual(rows[3]["new_wire"],0);self.assertEqual(rows[3]["coverage"]["failed"],1)
        self.assertIsNone(rows[4]["new_wire"]);self.assertIsNone(rows[4]["finished_at"]);self.assertIsNone(rows[4]["duration_seconds"])

    def test_only_existing_report_link_and_valid_actual_dates(self):
        store=temp_store(self);start=FIXED_NOW-timedelta(hours=1)
        runid=sid(start)
        with store.transaction() as conn:
            run_row(conn,runid,start,wire=1,report=runid+".md",sources=[])
        with TemporaryDirectory() as tmp:
            path=build_site(store,BASE/"site",Path(tmp)/"dist",now=FIXED_NOW)
            data=json.loads((path/"data.json").read_text())
            self.assertEqual(data["scanHistory"][0]["report"],"")
            (store.reports_dir/(runid+".md")).write_text("Synthetic memo")
            path=build_site(store,BASE/"site",Path(tmp)/"dist",now=FIXED_NOW)
            data=json.loads((path/"data.json").read_text())
            self.assertEqual(data["scanHistory"][0]["report"],"reports/"+runid+".md")
            self.assertEqual(data["scanHistory"][0]["duration_seconds"],120)
            self.assertEqual(data["scanHistory"][0]["started_at"],iso(start))

    def test_malformed_flags_are_unclassified_and_attention_names_are_bounded(self):
        from franky.scan_history import coverage_evidence
        sources=[{"name":"Blocked "+str(i),"status":"circuit_open"} for i in range(25)]
        sources += [{"name":"Malformed","status":"not_due","retry_deferred":"true"},
                    {"name":"Contradictory","status":"not_due","retry_deferred":True,"timing_invalid":True},
                    {"name":"Inconsistent","status":"ok","retry_deferred":True},
                    {"name":"Normal","status":"not_due"}]
        counts,attention=coverage_evidence(json.dumps(sources))
        self.assertEqual(counts["paused"],25);self.assertEqual(counts["unknown"],3)
        self.assertEqual(counts["not_due"],1);self.assertEqual(counts["read"],0)
        self.assertEqual(len(attention["paused"]),12)
        self.assertEqual(counts["total"],29)
        self.assertEqual(coverage_evidence('[{"name":"A","status":"ok"},{"name":"a","status":"ok"}]'),(None,{}))

    def test_same_second_suffix_uses_numeric_order_for_latest_memo_and_history(self):
        store=temp_store(self);start=FIXED_NOW-timedelta(hours=1);base=sid(start)
        with store.transaction() as conn:
            for i in (1,2,3,9,10,11,12):
                ident=base if i==1 else base+"-"+str(i)
                run_row(conn,ident,start,wire=1 if i!=12 else 0,findings=1 if i in (9,10,11) else 0,sources=[])
        self.assertEqual(store.latest_run_id(),base+"-12")
        data=store.dashboard_data(as_of=FIXED_NOW)
        self.assertEqual([r["run_id"] for r in data["summaries"]],[base+"-12",base+"-11",base+"-10",base+"-9"])
        self.assertEqual([r["run_id"] for r in data["scanHistory"]][:4],[base+"-12",base+"-11",base+"-10",base+"-9"])


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class ScanHistoryUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_history_filter_counts_and_distinct_wire_radar_outcomes(self):
        self.check("""
            const make=(id,wire,radar,status,coverage=null)=>({runId:id,newWire:wire,newRadar:radar,updatedRadar:0,watch:0,status,coverage});
            const rows=[make("one",5,0,"completed"),make("two",2,1,"completed_with_errors"),
                        make("three",0,0,"completed"),make("four",null,null,"interrupted"),
                        make("five",0,2,"completed")];
            assert.deepEqual(selectScanHistory(rows,"wire-only","").map(x=>x.runId),["one"]);
            assert.deepEqual(selectScanHistory(rows,"wire","").map(x=>x.runId),["one","two"]);
            assert.deepEqual(selectScanHistory(rows,"radar","").map(x=>x.runId),["two","five"]);
            assert.deepEqual(selectScanHistory(rows,"quiet","").map(x=>x.runId),["three"]);
            assert.deepEqual(selectScanHistory(rows,"unknown","").map(x=>x.runId),["four"]);
            assert.deepEqual(selectScanHistory(rows,"","attention").map(x=>x.runId),["two","four"]);
            assert.deepEqual(selectScanHistory(rows,"radar","attention").map(x=>x.runId),["two"]);
        """)

    def test_invalid_dates_legacy_schema_and_missing_counts_never_invent_a_scan(self):
        self.check("""
            const t="2026-11-04T10:00:00Z";
            const value={run_id:"FF-2026-11-04-100000",trigger:"schedule",status:"completed",started_at:t,finished_at:t,
              duration_seconds:0,new_wire:4,new_radar:0,updated_radar:0,watch:0,retained_wire:3,retained_radar:0,coverage:null,
              attention:{},report:"reports/FF-2026-11-04-100000.md"};
            assert.equal(normalizeScanHistory([value],2,t),null);
            assert.equal(normalizeScanHistory(undefined,3,t),null);
            const [row]=normalizeScanHistory([value],3,t);
            assert.equal(row.newWire,4);assert.equal(row.retainedWire,3);
            assert.match(scanHistoryCard(row),/4 new Wire/);
            assert.match(scanHistoryCard(row),/Coverage not recorded/);
            assert.match(scanHistoryCard(row),/3 retained Wire/);
            assert.equal(normalizeScanHistory([{...value,run_id:"<script>"}],3,t).length,0);
            const [bad]=normalizeScanHistory([{...value,started_at:"2026-11-31T10:00:00Z",finished_at:"2027-01-01T00:00:00Z",
              report:"javascript:alert(1)",new_wire:-1}],3,t);
            assert.equal(bad.startedAt,"");assert.equal(bad.finishedAt,"");
            assert.equal(bad.newWire,null);assert.equal(bad.report,"");
            assert.doesNotMatch(scanHistoryCard(bad),/javascript:|\b0 new Wire\b/);
        """)

    def test_exact_wire_capture_run_filter_and_share_do_not_confuse_later_observation(self):
        self.check("""
            const first="FF-2026-11-03-100000", second="FF-2026-11-04-100000", later="2026-11-04T12:00:00Z";
            const raw=[
              {url:"https://x.test/a",run_id:first,headline:"Old",date:"2026-11-03",desk:"Industry",source_name:"A",
                captured_at:"2026-11-03T10:00:00Z",later_observed_at:later},
              {url:"https://x.test/b",run_id:second,headline:"New",date:"2026-11-04",desk:"Research",source_name:"B",
                captured_at:"2026-11-04T10:00:00Z",later_observed_at:""}
            ];
            const rows=normalizeHeadlines(raw,3,later);
            assert.equal(rows.find(x=>x.url.endsWith("/a")).runId,first);
            assert.equal(rows.find(x=>x.url.endsWith("/b")).runId,second);
            state.findingsByUrl=indexFindings([{sourceUrl:raw[0].url}]);
            const selection=selectWireRows(rows,{source:"",desk:"",range:null,onlyScored:false,onlyWatched:false,onlyObserved:false,runId:first});
            assert.deepEqual(selection.pool.map(x=>x.url),[raw[0].url]);
            assert.equal(selection.scoredCount,1);assert.equal(selection.observedCount,1);assert.equal(selection.sourceCounts.get("B"),0);
            assert.equal(selectWireRows(rows,{source:"",desk:"Research",runId:first}).pool.length,0);
            const fragment=makeSharedFragment("timeline",{runId:first,scope:"all",observed:"1"});
            assert.deepEqual(parseViewHash(fragment).shared,{runId:first,scope:"all",observed:"1"});
            assert.equal(parseViewHash("#wire?v=1&runId=bad").invalidView,true);
            const item={runId:first,status:"completed",trigger:"schedule",startedAt:"",finishedAt:"",duration:null,
              newWire:7,newRadar:1,updatedRadar:0,watch:0,retainedWire:1,retainedRadar:1,coverage:null,attention:{},report:""};
            const html=scanHistoryCard(item);
            assert.match(html,/data-history-wire/);assert.match(html,/runId=FF-2026-11-03-100000/);
            assert.match(html,/data-history-radar/);
            assert.doesNotMatch(scanHistoryCard({...item,retainedWire:0,retainedRadar:0}),/data-history-wire|data-history-radar/);
          """)

    def test_history_totals_and_trigger_filter_never_turn_unknown_output_into_zero(self):
        self.check("""
          const rows=[
            {runId:"a",trigger:"schedule",status:"completed",newWire:7,newRadar:0,updatedRadar:0,watch:0,coverage:null},
            {runId:"b",trigger:"push",status:"completed_with_errors",newWire:11,newRadar:1,updatedRadar:2,watch:1,coverage:null},
            {runId:"c",trigger:"schedule",status:"interrupted",newWire:null,newRadar:null,updatedRadar:null,watch:null,coverage:null}
          ];
          assert.deepEqual(selectScanHistory(rows,"","","schedule").map(x=>x.runId),["a","c"]);
          assert.deepEqual(selectScanHistory(rows,"radar","attention","push").map(x=>x.runId),["b"]);
          const totals=scanHistoryTotals(rows);
          assert.deepEqual(totals.newWire,{known:18,missing:1});
          assert.deepEqual(totals.newRadar,{known:1,missing:1});
          assert.equal(totals.wireOnly,1);assert.equal(totals.attention,2);assert.equal(totals.coverageUnknown,3);
          assert.match(scanHistoryTotalsText(totals),/18 recorded new Wire/);
          assert.match(scanHistoryTotalsText(totals),/1 attempt missing/);
          assert.match(scanHistoryTotalsText(totals),/1 Wire-only/);
          assert.doesNotMatch(scanHistoryTotalsText(scanHistoryTotals([rows[2]])),/0 new Wire/);
        """)

    def test_numeric_same_second_order_for_latest_radar_and_memo(self):
        self.check("""
            const base="FF-2026-11-04-100000",nine=base+"-9",ten=base+"-10",eleven=base+"-11",next="FF-2026-11-04-100001";
            state.findings=[{runId:nine},{runId:ten},{runId:eleven}];
            state.watchlist=[];
            state.summaries=[{runId:base+"-12",findingsCount:0},{runId:eleven,findingsCount:1},{runId:nine,findingsCount:1}];
            assert.equal(getLatestFindingRunId(),eleven);
            assert.equal(getLatestRunId(),eleven);
            assert.deepEqual([next,ten,base,nine,eleven].sort(compareRunIds),[base,nine,ten,eleven,next]);
        """)

    def test_history_attention_links_only_to_exact_current_source_health(self):
        self.check("""
          state.sources=[{name:"Active",status:"ok"},{name:"Active Blog",status:"ok"}];
          const row={runId:"FF-2026-11-04-100000",status:"completed_with_errors",trigger:"schedule",startedAt:"",
            finishedAt:"",duration:null,newWire:2,newRadar:0,updatedRadar:0,watch:0,retainedWire:0,retainedRadar:0,report:"",
            coverage:{total:3,read:0,unchanged:0,failed:3,offline:0,not_due:0,paused:0,server_wait:0,invalid_timing:0,unknown:0},
            attention:{failed:["Active","Retired","<img src=x>"]}};
          const html=scanHistoryCard(row);
          assert.match(html,/data-history-source="Active"/);
          assert.doesNotMatch(html,/data-history-source="Active Blog"|data-history-source="Retired"|<img/);
          assert.match(html,/current health/i);
          assert.match(html,/Retired/);
          assert.match(html,/&lt;img/);
        """)
