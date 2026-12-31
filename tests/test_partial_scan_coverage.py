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

    def test_schema_v4_preserves_v3_features_and_requires_partial_bucket(self):
        self.check("""
        const generated="2026-11-04T12:00:00Z", run="FF-2026-11-04-100000";
        const capture="2026-11-03T10:00:00Z",later="2026-11-04T10:00:00Z";
        const blank={read:0,unchanged:0,failed:0,offline:0,not_due:0,paused:0,server_wait:0,invalid_timing:0,unknown:0};
        const source={name:"P",status:"ok",coverage_partial:true,retained_wire_count:1,configured_family:"Test"};
        const item={url:"https://x.test/one",headline:"Example",captured_at:capture,later_observed_at:later};
        const attempt={run_id:run,status:"completed",coverage:{total:1,...blank,partial:1},attention:{partial:["P"]}};
        const base={schema_version:4,generated_at:generated,latest_run_id:run,repository:"owner/repo",
         headlines:[item],findings:[],summaries:[],scanHistory:[attempt],watchlist:[],foundationalTools:[],sources:[source]};
        (async()=>{
          assert.equal(DATA_SCHEMA_VERSION,4);
          global.fetch=async()=>({ok:true,json:async()=>base});
          const current=await loadFrankyData();
          assert.equal(current.headlines[0].laterObservedAt,later);
          assert.equal(current.scanHistory[0].coverage.partial,1);
          assert.equal(current.sources[0].coverage_partial,true);
          assert.equal(current.sources[0].retained_wire_count,1);
          const archive={schema_version:2,generated_at:generated,latest_run_id:run,repository:"owner/repo",base_count:1,total_count:2,
            headlines:[{...item,url:"https://x.test/older"}]};
          assert.equal(mergeWireSupplement(archive,current.headlines,current.meta).length,2);
          assert.throws(()=>mergeWireSupplement({...archive,schema_version:1},current.headlines,current.meta),/snapshot/i);
          const previous={...base,schema_version:3,scanHistory:[{...attempt,coverage:{total:1,...blank,read:1},attention:{}}],sources:[{name:"P",status:"ok",retained_wire_count:1,detail:"1 article pages failed (HTTP 403)"}]};
          global.fetch=async()=>({ok:true,json:async()=>previous});
          const old=await loadFrankyData();
          assert.equal(old.headlines[0].laterObservedAt,later);
          assert.equal(old.scanHistory[0].coverage.partial,0);
          assert.equal(old.sources[0].retained_wire_count,1);
          assert.equal(old.sources[0].coverage_partial,true);
          assert.equal(mergeWireSupplement(archive,old.headlines,old.meta).length,2);
          const counts={attempts:1,exact:{...blank,read:1},name_only:blank,other_url:0,not_listed:0,missing_coverage:0};
          state.meta={schemaVersion:3};assert.equal(sourceRecentEvidence({recent_checks:counts}).exact.partial,0);
          state.meta={schemaVersion:4};assert.equal(sourceRecentEvidence({recent_checks:counts}),null);
          assert.equal(sourceRecentEvidence({recent_checks:{...counts,exact:{...blank,partial:1},name_only:{...blank,partial:0}}}).exact.partial,1);
          const model={url:"https://huggingface.co/example/model",source_name:"Hugging Face: Trending models",headline:"Model",captured_at:capture,
            catalog_observation:{observed_at:later,license:"mit",task:"text-generation",library:"transformers",gate:"not_gated",license_conflict:false}};
          assert.equal(normalizeHeadlines([model],4,generated)[0].catalogObservation.license,"mit");
          assert.equal(normalizeHeadlines([model],3,generated)[0].catalogObservation.license,"mit");
          assert.equal(normalizeHeadlines([model],2,generated)[0].catalogObservation,null);
          assert.equal(snapshotRelation(generated,generated,4,3),"newer");
          assert.equal(snapshotRelation(generated,generated,3,4),"older");
          assert.equal(normalizeScanHistory(previous.scanHistory,4,generated)[0].coverage,null);
          assert.throws(()=>validateDataSnapshot({...base,schema_version:5}),/format changed/);
          assert.throws(()=>validateDataSnapshot({...base,headlines:[{url:item.url}]}),/observation/);
        })().catch(e=>{console.error(e);process.exitCode=1});
        """)
