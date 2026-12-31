"""A new scan must not reach a server via redirects before its saved deadline."""
import json
import unittest
from datetime import timedelta

from franky.scanner import run_scan
from .helpers import FIXED_NOW, FakeSite, quick_fetcher, source_for, temp_store

class SavedAuthorityGates(unittest.TestCase):
    def setUp(self):
        self.a=FakeSite({"/robots.txt":"User-agent: *\nAllow: /\n"})
        self.b=FakeSite({"/robots.txt":"User-agent: *\nAllow: /\n"})
        self.addCleanup(self.a.close);self.addCleanup(self.b.close)
        self.store=temp_store(self)
    def source(self,site,path,name):
        return source_for(site.base+path,kind="api",adapter="hacker_news",name=name,cadence_hours=1)
    def scan(self,sources,at):
        f=quick_fetcher();f.clock=lambda:at
        return run_scan(self.store,sources,fetcher=f,now=at,today=at.date(),force=True)
    def test_responding_authority_persisted_after_redirect(self):
        self.a.routes["/start"]=(302,"",{"Location":self.b.base+"/slow"})
        self.b.routes["/slow"]=(429,"wait",{"Retry-After":"14400"})
        self.b.routes["/sibling"]=(200,json.dumps({"hits":[]}),{"Content-Type":"application/json"})
        a=self.source(self.a,"/start","A");b=self.source(self.b,"/sibling","B")
        self.scan([a],FIXED_NOW)
        from franky.state import save, restore
        from franky.store import Store
        save(self.store)
        self.assertTrue(restore(self.store.data_dir))
        self.store=Store(self.store.data_dir)
        later=FIXED_NOW+timedelta(hours=3)
        r=self.scan([b],later)
        self.assertEqual(self.b.hits("/sibling"),0)
        self.assertEqual(r["status"],"nothing_due")
        self.assertIn("Retry-After",r["sources"][0]["detail"])
        data=self.store.dashboard_data(observation_sources=[b],include_configured_sources=True,as_of=later)
        self.assertEqual(data["sources"][0]["eligibility"]["server_wait_until"],"2026-11-04T16:00:00Z")
        self.assertNotIn("server_retry_authority",data)
        self.scan([b],FIXED_NOW+timedelta(hours=4))
        self.assertEqual(self.b.hits("/sibling"),1)
        with self.store.reader() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM server_retry_authority").fetchone()[0],0)
    def test_saved_deadline_blocks_redirect_from_other_due_source(self):
        self.a.routes["/slow"]=(429,"wait",{"Retry-After":"14400"})
        self.a.routes["/target"]=(200,json.dumps({"hits":[]}),{"Content-Type":"application/json"})
        self.b.routes["/start"]=(302,"",{"Location":self.a.base+"/target"})
        a=self.source(self.a,"/slow","A");b=self.source(self.b,"/start","B")
        self.scan([a],FIXED_NOW)
        r=self.scan([b],FIXED_NOW+timedelta(hours=3))
        self.assertEqual(self.a.hits("/target"),0)
        self.assertEqual(self.a.hits("/robots.txt"),1)
        self.assertIn("Retry-After",r["sources"][0]["detail"])


    def test_legacy_wait_and_invalid_wait_block_redirect_without_inventing_http_status(self):
        a=self.source(self.a,"/slow","A");b=self.source(self.b,"/start","B")
        self.a.routes["/target"]=(200,json.dumps({"hits":[]}),{"Content-Type":"application/json"})
        self.b.routes["/start"]=(302,"",{"Location":self.a.base+"/target"})
        for deadline in ("2026-11-04T16:00:00Z","bad"):
            self.store=temp_store(self)
            with self.store.transaction() as conn:
                conn.execute("INSERT OR REPLACE INTO source_state(url,name,status,retry_not_before) VALUES(?,?,?,?)",
                              (a["url"],"A","error",deadline))
            r=self.scan([b],FIXED_NOW)
            self.assertEqual(self.a.hits("/target"),0)
            self.assertEqual(self.a.hits("/robots.txt"),0)
            self.assertNotIn("HTTP 429",r["sources"][0]["detail"])
        self.assertIn("Invalid saved",r["sources"][0]["detail"])

    def test_partial_article_on_other_authority_defers_that_authority(self):
        from .helpers import rss, FEED_HEADERS
        self.a.routes["/feed"]=(200,rss(("A local agent",self.b.base+"/article","Wed, 04 Nov 2026 10:00:00 GMT","Short summary")),FEED_HEADERS)
        self.b.routes["/article"]=(429,"wait",{"Retry-After":"14400"})
        self.b.routes["/sibling"]=(200,json.dumps({"hits":[]}),{"Content-Type":"application/json"})
        a=source_for(self.a.base+"/feed",kind="feed",name="Partial",cadence_hours=1,read_articles=True)
        b=self.source(self.b,"/sibling","B")
        r=self.scan([a],FIXED_NOW)
        self.assertEqual(r["sources"][0]["status"],"ok")
        self.assertEqual(self.b.hits("/article"),1)
        self.assertEqual(self.scan([b],FIXED_NOW+timedelta(hours=3))["status"],"nothing_due")
        self.assertEqual(self.b.hits("/sibling"),0)
