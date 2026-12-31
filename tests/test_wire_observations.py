"""Later same-source ledger observations are separate from publication and capture times."""
import json
import shutil
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from franky.scanner import run_scan
from franky.site import build_site
from franky.timeutil import iso
from . import test_dashboard_logic as dashboard
from .helpers import FIXED_NOW,FIXED_TODAY,FakeSite,quick_fetcher,source_for,temp_store,rss,FEED_HEADERS
from .test_api_sources import ROBOTS_OK


class WireObservationPublication(unittest.TestCase):
    def test_initial_unchanged_and_changed_same_source_keep_original_dates(self):
        store=temp_store(self);site=FakeSite(dict(ROBOTS_OK));self.addCleanup(site.close)
        source=source_for(site.base+"/feed",name="Example",wire_only=True)
        url=site.base+"/story"
        def scan(title,now):
            site.routes["/feed"]=(200,rss((title,url,"Tue, 03 Nov 2026 10:00:00 GMT","Brief")),FEED_HEADERS)
            return run_scan(store,[source],fetcher=quick_fetcher(),now=now,today=FIXED_TODAY,force=True)
        scan("Original story",FIXED_NOW)
        later=FIXED_NOW+timedelta(hours=2)
        original=store.dashboard_data(observation_sources=[source],as_of=later)["headlines"][0]
        self.assertEqual(original["later_observed_at"],"")
        scan("Original story",FIXED_NOW+timedelta(minutes=5))
        self.assertEqual(store.dashboard_data(observation_sources=[source],as_of=later)["headlines"][0],original)
        scan("Edited story",later)
        item=store.dashboard_data(observation_sources=[source],as_of=later)["headlines"][0]
        self.assertEqual(item["later_observed_at"],iso(later))
        self.assertEqual(item["captured_at"],original["captured_at"])
        self.assertEqual(item["published_at"],original["published_at"])
        self.assertEqual(item["date"],original["date"])
        self.assertEqual(item["run_id"],original["run_id"])
        self.assertEqual(item["headline"],"Edited story")
        self.assertEqual(store.dashboard_data()["headlines"][0]["later_observed_at"],"")
        with store.reader() as conn:
            self.assertNotIn("later_observed_at",dict(conn.execute("SELECT * FROM headlines").fetchone()))

    def test_only_enabled_unambiguous_exact_owner_and_valid_later_time(self):
        store=temp_store(self)
        first="2026-11-03T10:00:00Z";later="2026-11-04T10:00:00Z"
        rows=[
          ("ok","A","https://a.test/feed",later),
          ("other","A","https://b.test/feed",later),
          ("disabled","B","https://b.test/feed",later),
          ("ambiguous","C","https://c.test/feed",later),
          ("same","A","https://a.test/feed",first),
          ("bad","A","https://a.test/feed","bad"),
          ("naive","A","https://a.test/feed","2026-11-04T10:00:00"),
          ("future","A","https://a.test/feed","2027-11-04T10:00:00Z"),
          ("missing","Missing","https://missing.test/feed",later),
        ]
        with store.transaction() as conn:
            for name,source,owner,observed in rows:
                url="https://story.test/"+name
                conn.execute("INSERT INTO headlines(url,run_id,date,captured_at,headline,desk,source_name,signal) VALUES(?,'r','2026-11-03',?,'Synthetic','Industry',?,'signal')",(url,first,source))
                conn.execute("INSERT INTO seen_items(url,source_url,fingerprint,outcome,first_seen,last_seen) VALUES(?,?,'f','wire',?,?)",(url,owner,first,observed))
        sources=[{"name":"A","url":"https://a.test/feed"},{"name":"B","url":"https://b.test/feed","enabled":False},
                 {"name":"C","url":"https://c.test/feed"},{"name":"C","url":"https://other.test/feed"}]
        data=store.dashboard_data(observation_sources=sources,as_of=FIXED_NOW)["headlines"]
        annotated={row["url"]:row["later_observed_at"] for row in data if row["later_observed_at"]}
        self.assertEqual(annotated,{"https://story.test/ok":later})
        self.assertTrue(all(row["signal"]=="signal" for row in data))

    def test_base_and_supplement_use_versioned_observation_contract_without_writes(self):
        store=temp_store(self);first="2026-11-03T10:00:00Z";later="2026-11-04T10:00:00Z"
        with store.transaction() as conn:
            for i in range(155):
                url="https://story.test/%03d"%i
                conn.execute("INSERT INTO headlines(url,run_id,date,captured_at,headline,desk,source_name) VALUES(?,'r','2026-11-03',?,'Synthetic','Industry','Example')",(url,first))
                conn.execute("INSERT INTO seen_items(url,source_url,fingerprint,outcome,first_seen,last_seen) VALUES(?,'https://example.test/feed','f','wire',?,?)",(url,first,later))
        sources=[{"name":"Example","url":"https://example.test/feed"}]
        before=store.dashboard_data()
        with TemporaryDirectory() as tmp:
            out=build_site(store,Path(__file__).resolve().parents[1]/"site",Path(tmp)/"dist",now=FIXED_NOW,sources=sources,repository="owner/repo")
            base=json.loads((out/"data.json").read_text());extra=json.loads((out/"wire-more.json").read_text())
        self.assertEqual((base["schema_version"],extra["schema_version"]),(3,2))
        self.assertEqual((len(base["headlines"]),len(extra["headlines"])),(150,5))
        self.assertTrue(all(r["later_observed_at"]==later for r in base["headlines"]+extra["headlines"]))
        self.assertEqual(store.dashboard_data(),before)


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class WireObservationUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_v3_observation_is_validated_separate_from_sort_and_hn_context(self):
        self.check(r"""
            const first="2026-11-03T10:00:00Z", later="2026-11-04T10:00:00Z", generated="2026-11-04T12:00:00Z";
            const row={url:"https://x.test/story",headline:"Story",date:"2026-11-03",published_at:first,captured_at:first,source_name:"Hacker News: AI",signal:"2 points and 1 comment on Hacker News\nHN discussion ID: 123",later_observed_at:later};
            const [item]=normalizeHeadlines([row],3,generated);
            assert.equal(item.laterObservedAt,later);assert.equal(item.when,Date.parse(first));
            assert.equal(item.signal,"2 points and 1 comment on Hacker News");
            assert.equal(hnDiscussionUrl(item),"https://news.ycombinator.com/item?id=123");
            assert.equal(normalizeHeadlines([row],2,generated)[0].laterObservedAt,"");
            for(const bad of ["2026-11-05T10:00:00Z",first,"2026-11-04T10:00:00","bad","2026-11-31T10:00:00Z"]){
                assert.equal(normalizeHeadlines([{...row,later_observed_at:bad}],3,generated)[0].laterObservedAt,"");
            }
        """)

    def test_legacy_and_current_snapshot_versions_cannot_mix_supplements(self):
        self.check("""
            const generated="2026-11-04T12:00:00Z";
            const row={url:"https://x.test/older",headline:"Older",desk:"Industry",captured_at:"2026-11-03T10:00:00Z",later_observed_at:"2026-11-04T10:00:00Z"};
            const base=[{url:"https://x.test/base",when:Date.parse(generated)}];
            const meta={schemaVersion:3,generatedAt:generated,latestRunId:"run",repository:"owner/repo"};
            const payload={schema_version:2,generated_at:generated,latest_run_id:"run",repository:"owner/repo",base_count:1,total_count:2,headlines:[row]};
            assert.equal(mergeWireSupplement(payload,base,meta)[1].laterObservedAt,row.later_observed_at);
            assert.throws(()=>mergeWireSupplement({...payload,schema_version:1},base,meta),/wire|snapshot/i);
            assert.throws(()=>mergeWireSupplement(payload,base,{...meta,schemaVersion:2}),/wire|snapshot/i);
            assert.throws(()=>mergeWireSupplement({...payload,headlines:[{...row,later_observed_at:undefined}]},base,meta),/wire|snapshot/i);
            const old=mergeWireSupplement({...payload,schema_version:1},base,{...meta,schemaVersion:2});
            assert.equal(old[1].laterObservedAt,"");
        """)

    def test_later_observation_filter_counts_and_labels_preserve_event_time(self):
        self.check("""
            const first="2026-11-03T10:00:00Z", later="2026-11-04T10:00:00Z", generated="2026-11-04T12:00:00Z";
            const row=(url,source,obs)=>({url,headline:"Local model",date:"2026-11-03",published_at:first,captured_at:first,source_name:source,desk:"Industry",later_observed_at:obs});
            const rows=normalizeHeadlines([row("https://a.test/both","A",later),row("https://a.test/observe","A",later),row("https://b.test/watch","B",""),row("https://b.test/score","B","")],3,generated);
            state.findingsByUrl=indexFindings([{sourceUrl:rows[0].url},{sourceUrl:rows[3].url}]);
            state.watchByUrl=indexWatchlist([{sourceUrl:rows[0].url},{sourceUrl:rows[2].url}]);
            const opts={source:"",desk:"Industry",range:null,onlyScored:false,onlyWatched:false,onlyObserved:false};
            const all=selectWireRows(rows,opts);
            assert.equal(all.observedCount,2);assert.equal(all.scoredCount,2);assert.equal(all.watchedCount,2);
            const observed=selectWireRows(rows,{...opts,onlyObserved:true});
            assert.deepEqual(observed.pool.map(x=>x.url),[rows[0].url,rows[1].url]);
            assert.equal(observed.scoredCount,1);assert.equal(observed.watchedCount,1);
            assert.equal(observed.sourceCounts.get("A"),2);assert.equal(observed.sourceCounts.get("B"),0);
            const both=selectWireRows(rows,{...opts,onlyObserved:true,onlyScored:true,onlyWatched:true});
            assert.deepEqual(both.pool.map(x=>x.url),[rows[0].url]);assert.equal(both.observedCount,1);
            assert.equal(rows[0].when,Date.parse(first));assert.equal(timelineStamp(rows[0]).date,timelineStamp(rows[3]).date);
            assert.match(wireObservationMarkup(rows[0]),/Observed again/);
            assert.match(wireObservationMarkup(rows[0]),/not a publication date or verified revision/i);
            assert.match(wireObservationMarkup(rows[0]),/datetime="2026-11-04T10:00:00Z"/);
            assert.equal(wireObservationMarkup(rows[3]),"");
        """)

    def test_observation_share_and_same_time_schema_upgrade(self):
        self.check("""
            const data={source:"Example",period:"7",observed:"1",watched:"1"};
            assert.deepEqual(parseViewHash(makeSharedFragment("wire",data)).shared,data);
            assert.equal(parseViewHash("#wire?v=1&observed=0").invalidView,true);
            assert.equal(parseViewHash("#radar?v=1&observed=1").invalidView,true);
            assert.equal(parseViewHash("#wire?v=1&watched=1").shared.observed,undefined);
            const stamp="2026-11-04T12:00:00Z";
            assert.equal(snapshotRelation(stamp,stamp,3,2),"newer");
            assert.equal(snapshotRelation(stamp,stamp,2,3),"older");
            assert.equal(snapshotRelation(stamp,stamp,3,3),"same");
        """)
