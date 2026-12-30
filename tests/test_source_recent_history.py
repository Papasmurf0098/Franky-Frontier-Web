"""Source-name history stays distinct from exact configured URL evidence."""
import json
import shutil
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from franky.scanner import run_scan
from franky.site import build_site
from franky.timeutil import iso
from .helpers import FIXED_NOW,temp_store,FakeSite,quick_fetcher,source_for
from .test_api_sources import ROBOTS_OK,JSON_HEADERS
from .test_scan_history import run_row,sid
from . import test_dashboard_logic as dashboard

BASE=Path(__file__).resolve().parents[1]

class RecentSourceHistory(unittest.TestCase):
    def test_identity_qualified_history_never_assigns_other_url_or_missing_outcome(self):
        store=temp_store(self)
        now=FIXED_NOW-timedelta(hours=10)
        all_rows=[
            [{"name":"A","url":"https://a.test/feed","status":"ok"},{"name":"B","status":"not_modified"}],
            [{"name":"A","status":"error"},{"name":"B","url":"https://b.test/feed","status":"not_due"}],
            [{"name":"A","url":"https://retired.test/feed","status":"ok"}],
            [{"name":"A","url":"https://a.test/feed","status":"not_due","retry_deferred":True}],
            None,
            [{"name":"B","status":"ok"},{"name":"B","status":"error"}]
        ]
        with store.transaction() as conn:
            for i,rows in enumerate(all_rows):
                start=now+timedelta(hours=i)
                run_row(conn,sid(start),start,sources=rows)
        configs=[{"name":"A","url":"https://a.test/feed"},{"name":"B","url":"https://b.test/feed"},
                 {"name":"New","url":"https://new.test/feed"}]
        data=store.dashboard_data(observation_sources=configs,include_configured_sources=True,as_of=FIXED_NOW)
        sources={r["name"]:r["recent_checks"] for r in data["sources"]}
        a=sources["A"]
        self.assertEqual(a["attempts"],6)
        self.assertEqual(a["exact"]["read"],1);self.assertEqual(a["exact"]["server_wait"],1)
        self.assertEqual(a["name_only"]["failed"],1);self.assertEqual(a["other_url"],1)
        self.assertEqual(a["not_listed"],0);self.assertEqual(a["missing_coverage"],2)
        b=sources["B"]
        self.assertEqual(b["exact"]["not_due"],1);self.assertEqual(b["name_only"]["unchanged"],1)
        self.assertEqual(b["not_listed"],2);self.assertEqual(b["missing_coverage"],2)
        self.assertEqual(sources["New"]["not_listed"],4);self.assertEqual(sources["New"]["missing_coverage"],2)
        self.assertNotIn("retired.test",json.dumps(a))
        with TemporaryDirectory() as tmp:
            out=build_site(store,BASE/"site",Path(tmp)/"dist",now=FIXED_NOW,sources=configs)
            self.assertEqual(json.loads((out/"data.json").read_text())["sources"],data["sources"])

    def test_new_checked_source_result_records_exact_configured_identity(self):
        store=temp_store(self);site=FakeSite(dict(ROBOTS_OK,**{"/api":(200,json.dumps({"hits":[]}),JSON_HEADERS)}))
        self.addCleanup(site.close)
        s=source_for(site.base+"/api",kind="api",adapter="hacker_news",name="Exact Source")
        result=run_scan(store,[s],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_NOW.date())
        with store.reader() as conn:
            rows=json.loads(conn.execute("SELECT sources_json FROM runs WHERE run_id=?",(result["run_id"],)).fetchone()[0])
        self.assertEqual(rows[0]["url"],s["url"])
        recent=store.dashboard_data(observation_sources=[s],include_configured_sources=True,as_of=FIXED_NOW)["sources"][0]["recent_checks"]
        self.assertEqual(recent["exact"]["read"],1)
        self.assertEqual(recent["name_only"]["read"],0)


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class SourceHistoryUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_and_name_only_groups_and_unknown_coverage_are_visible_separately(self):
        self.check("""
          const blank={read:0,unchanged:0,failed:0,offline:0,not_due:0,paused:0,server_wait:0,invalid_timing:0,unknown:0};
          const row={name:"A",recent_checks:{attempts:6,exact:{...blank,read:1,server_wait:1},
            name_only:{...blank,failed:1},other_url:1,not_listed:0,missing_coverage:2}};
          const html=sourceRecentHistoryMarkup(row);
          assert.match(html,/2 exact URL.*1 name-only/i);
          assert.match(html,/Exact configured URL/);assert.match(html,/1 read.*1 server wait/);
          assert.match(html,/Matching recorded name only/);assert.match(html,/1 could not read/);
          assert.match(html,/1 different or unverified URL/);assert.match(html,/2 attempts with coverage unavailable/);
          assert.equal(sourceRecentHistoryMarkup({name:"Old"}),"");
          assert.equal(sourceRecentHistoryMarkup({...row,recent_checks:{...row.recent_checks,attempts:4}}),"");
          assert.doesNotMatch(sourceRecentHistoryMarkup({...row,name:"<script>"}),/<script>/);
        """)

    def test_masthead_reports_incomplete_coverage_and_never_uses_publication_time_as_scan_finish(self):
        self.check("""
          const run="FF-2026-11-04-100000",started="2026-11-04T10:00:00Z",finish="2026-11-04T10:02:00Z";
          state.meta={latestRunId:run,generatedAt:"2026-11-04T12:00:00Z"};
          state.summaries=[{runId:run,status:"completed",finishedAt:finish,headlinesCount:7,findingsCount:0,updatedCount:0,watchCount:0}];
          state.scanHistory=[{runId:run,status:"completed",startedAt:started,finishedAt:finish,newWire:7,newRadar:0,updatedRadar:0,watch:0,
            coverage:{read:16,unchanged:5,failed:0,offline:0,not_due:47,paused:1,server_wait:0,invalid_timing:0,unknown:0}}];
          const text=describeLastScan();
          assert.match(text,/7 new headlines/);assert.match(text,/partial coverage/i);assert.match(text,/1 source/);
          assert.match(text,/href="#scan-history"/);
          state.scanHistory=null;state.summaries[0].status="completed_with_errors";
          assert.match(describeLastScan(),/incomplete coverage/i);
          state.summaries=[{runId:run,status:"failed",finishedAt:"",runDate:"2026-11-04"}];
          const failed=describeLastScan();
          assert.match(failed,/failed/i);assert.match(failed,/time not recorded/i);assert.doesNotMatch(failed,/nothing new/);
          state.scanHistory=[{runId:run,status:"interrupted",startedAt:started,finishedAt:"",newWire:null,newRadar:null,updatedRadar:null,watch:null,coverage:null}];
          assert.match(describeLastScan(),/interrupted/i);assert.match(describeLastScan(),/started/i);
          assert.deepEqual(parseViewHash("#scan-history"),{page:"sources",anchor:"scanHistory"});
        """)

    def test_history_order_includes_name_only_evidence_but_unknown_not_ranked_as_zero(self):
        self.check("""
          const empty={read:0,unchanged:0,failed:0,offline:0,not_due:0,paused:0,server_wait:0,invalid_timing:0,unknown:0};
          const row=(name,exact,nameOnly,missing=0)=>({name,status:"ok",recent_checks:{attempts:5,exact:{...empty,...exact},name_only:{...empty,...nameOnly},
             other_url:0,not_listed:5-missing-Object.values(exact).reduce((a,b)=>a+b,0)-Object.values(nameOnly).reduce((a,b)=>a+b,0),missing_coverage:missing}});
          const rows=[{name:"Unknown",status:"error"},row("Clean",{read:3},{}),row("Old errors",{}, {failed:4}),
            row("Paused",{paused:3},{}),row("Unlisted",{}, {})];
          assert.deepEqual(selectSourceHealth(rows,"",false,false,"",Date.now(),"history").map(x=>x.name),
            ["Old errors","Paused","Clean","Unknown","Unlisted"]);
          assert.equal(sourceHistoryIssueCount(rows[2]),4);assert.equal(sourceHistoryIssueCount(rows[0]),null);
          assert.equal(sourceHistoryIssueCount(rows[4]),null);
          assert.match(sourceRecentHistoryMarkup(rows[2]),/4 recorded issues or deferrals/);
        """)
