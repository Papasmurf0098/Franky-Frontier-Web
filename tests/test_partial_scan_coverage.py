"""Partial article failures must remain visible without discarding usable news."""
import json
import shutil
import unittest
from datetime import timedelta
from franky.scan_history import coverage_evidence,summarize_source_history
from franky.scanner import run_scan
from .helpers import FIXED_NOW, FIXED_TODAY, FakeSite, FEED_HEADERS, quick_fetcher, rss, source_for, temp_store
from . import test_dashboard_logic as dashboard

class PartialCoverage(unittest.TestCase):
    def test_partial_read_persists_and_later_recovery_is_distinct(self):
        site=FakeSite({"/robots.txt":(200,"User-agent: *\nAllow: /",{})})
        self.addCleanup(site.close)
        date="Wed, 04 Nov 2026 10:00:00 GMT"
        site.routes["/feed"]=(200,rss(("Usable",site.base+"/good",date,"An official release for home workflows. "*12),
            ("Deferred",site.base+"/later",date,"")),{**FEED_HEADERS,"ETag":'"feed-v1"'})
        site.routes["/later"]=(503,"Temporary",{})
        source=source_for(site.base+"/feed",read_articles=True,wire_only=True,cadence_hours=1)
        store=temp_store(self)
        first=run_scan(store,[source],fetcher=quick_fetcher(attempts=1),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(first["headlines"],1)
        self.assertTrue(first["sources"][0].get("coverage_partial"))
        self.assertEqual(store.source_state(source["url"])["etag"],"")
        with store.reader() as conn:
            raw=conn.execute("SELECT sources_json FROM runs WHERE run_id=?",(first["run_id"],)).fetchone()[0]
        self.assertIs(json.loads(raw)[0]["coverage_partial"],True)
        coverage,attention=coverage_evidence(raw)
        self.assertEqual((coverage["read"],coverage["partial"]),(0,1))
        self.assertEqual(attention["partial"],[source["name"]])
        partial_snapshot=store.dashboard_data(observation_sources=[source],include_configured_sources=True,as_of=FIXED_NOW+timedelta(minutes=1))
        self.assertIs(partial_snapshot["sources"][0].get("coverage_partial"),True)
        site.routes["/later"]=(200,"<html><head><title>Recovered</title></head><body><article>Official release description.</article></body></html>",{})
        second=run_scan(store,[source],fetcher=quick_fetcher(attempts=1),now=FIXED_NOW+timedelta(hours=2),today=FIXED_TODAY)
        self.assertEqual(second["headlines"],1)
        self.assertFalse(second["sources"][0].get("coverage_partial"))
        self.assertEqual(store.source_state(source["url"])["etag"],'"feed-v1"')
        snapshot=store.dashboard_data(observation_sources=[source],include_configured_sources=True,as_of=FIXED_NOW+timedelta(days=1))
        recent=snapshot["sources"][0]["recent_checks"]["exact"]
        self.assertEqual((recent["read"],recent["partial"]),(1,1))
        self.assertFalse(snapshot["sources"][0].get("coverage_partial",False))

    def test_legacy_diagnostic_and_malformed_partial_flags(self):
        rows=[
            {"name":"Legacy","status":"ok","detail":"1 article pages failed (HTTP 403)"},
            {"name":"Explicit","status":"ok","coverage_partial":True},
            {"name":"Ordinary","status":"ok","coverage_partial":False},
            {"name":"Malformed","status":"ok","coverage_partial":"yes"},
            {"name":"Contradictory","status":"not_due","coverage_partial":True},
            {"name":"Unrelated","status":"ok","detail":"article pages failed was mentioned in a title"},
        ]
        coverage,attention=coverage_evidence(json.dumps(rows))
        self.assertEqual((coverage["partial"],coverage["read"],coverage["unknown"]),(2,2,2))
        self.assertEqual(attention["partial"],["Legacy","Explicit"])
        self.assertNotIn("HTTP 403",json.dumps(attention))

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class PartialUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check
    def test_partial_visible_in_attention_masthead_and_source_history(self):
        self.check("""
        const blank={read:0,unchanged:0,failed:0,offline:0,not_due:0,paused:0,server_wait:0,invalid_timing:0,unknown:0};
        assert.equal(normalizeScanCoverage({total:1,...blank,read:1}).partial,0);
        assert.equal(normalizeScanCoverage({total:1,...blank,partial:-1}),null);
        const coverage=normalizeScanCoverage({total:1,...blank,partial:1});
        assert.equal(coverage.partial,1);
        const run="FF-2026-11-04-100000";
        const attempt={runId:run,status:"completed",coverage,attention:{partial:["P"]},newWire:1,newRadar:0,updatedRadar:0,watch:0,finishedAt:"2026-11-04T10:02:00Z"};
        assert.equal(scanHasAttention(attempt),true);
        assert.deepEqual(scanAttentionBuckets(attempt,"P"),["partial"]);
        state.meta={latestRunId:run,generatedAt:"2026-11-04T12:00:00Z"};
        state.scanHistory=[attempt];
        assert.match(describeLastScan(),/partial coverage/i);
        assert.match(describeLastScan(),/partially read/i);
        const source={name:"P",status:"ok",coverage_partial:true,recent_checks:{attempts:1,exact:{...blank,partial:1},name_only:blank,other_url:0,not_listed:0,missing_coverage:0}};
        assert.equal(sourceHistoryIssueCount(source),1);
        assert.equal(sourceInfo(source).label,"Partially read");
        assert.deepEqual(sourceHealthCounts([source]),{read:0,unchanged:0,attention:1});
        assert.match(sourceAttentionSummary([source]),/1 partially read/);
        assert.deepEqual(selectSourceHealth([source],"",true),[source]);
        assert.match(sourceRecentHistoryMarkup(source),/1 partially read/);
        """)
