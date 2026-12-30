"""A corrected explicit source date can recover an untouched stale candidate."""
import json
import unittest
from datetime import timedelta

from franky.scanner import run_scan
from .helpers import FIXED_NOW,FIXED_TODAY,FakeSite,quick_fetcher,source_for,temp_store,rss,FEED_HEADERS
from .test_api_sources import hn_hit,JSON_HEADERS,ROBOTS_OK,api_source


class StaleDateRecovery(unittest.TestCase):
    def setUp(self):
        self.store=temp_store(self)
        self.site=FakeSite(dict(ROBOTS_OK));self.addCleanup(self.site.close)
        self.api=api_source(self.site.base+"/api",name="Hacker News: AI")
        self.old="2026-08-03T10:00:00Z"
        self.fresh="2026-11-03T10:00:00Z"
        self.clock=FIXED_NOW

    def scan(self,source):
        result=run_scan(self.store,[source],fetcher=quick_fetcher(),now=self.clock,today=FIXED_TODAY,force=True)
        self.clock+=timedelta(minutes=1)
        return result

    def respond(self,created_at,**overrides):
        self.site.routes["/api"]=(200,json.dumps({"hits":[hn_hit(created_at=created_at,points=340,**overrides)]}),JSON_HEADERS)

    def test_api_corrected_date_recovers_previously_stale_candidate_once(self):
        self.respond(self.old)
        old=self.scan(self.api)
        self.assertEqual((old["headlines"],old["stale"]),(0,1))
        before=self.store.seen_item("https://example.test/tool")
        for invalid in ["", "2026-12-01T10:00:00Z", self.old]:
            self.respond(invalid)
            result=self.scan(self.api)
            self.assertEqual((result["headlines"],result["findings"]),(0,0))
            self.assertEqual(self.store.seen_item("https://example.test/tool")["outcome"],"stale")
        self.respond(self.fresh)
        result=self.scan(self.api)
        self.assertEqual((result["headlines"],result["findings"],result["updated"]),(1,1,0))
        data=self.store.dashboard_data()
        self.assertEqual(data["findings"][0]["status"],"New")
        self.assertEqual(data["findings"][0]["date"],self.fresh[:10])
        after=self.store.seen_item("https://example.test/tool")
        self.assertEqual(after["fingerprint"],before["fingerprint"])
        self.assertEqual(after["first_seen"],before["first_seen"])
        replay=self.scan(self.api)
        self.assertEqual((replay["headlines"],replay["findings"],replay["updated"]),(0,0,0))

    def test_wire_feed_explicit_boundary_recovery_and_replay(self):
        source=source_for(self.site.base+"/feed",wire_only=True)
        url=self.site.base+"/story"
        def feed(stamp):
            self.site.routes["/feed"]=(200,rss(("Unchanged headline",url,stamp,"Stable summary")),FEED_HEADERS)
        feed("Mon, 03 Aug 2026 10:00:00 GMT")
        self.assertEqual(self.scan(source)["stale"],1)
        feed("")
        self.assertEqual(self.scan(source)["headlines"],0)
        boundary=(FIXED_TODAY-timedelta(days=60)).strftime("%a, %d %b %Y 10:00:00 GMT")
        feed(boundary)
        self.assertEqual(self.scan(source)["headlines"],1)
        self.assertEqual(self.store.dashboard_data()["headlines"][0]["date"],(FIXED_TODAY-timedelta(days=60)).isoformat())
        self.assertEqual(self.site.hits("/story"),0)
        self.assertEqual(self.scan(source)["headlines"],0)

    def test_different_source_cannot_claim_existing_stale_identity(self):
        self.respond(self.old);self.scan(self.api)
        other=api_source(self.site.base+"/second",name="Another HN source")
        self.site.routes["/second"]=(200,json.dumps({"hits":[hn_hit(created_at=self.fresh,points=340)]}),JSON_HEADERS)
        result=self.scan(other)
        self.assertEqual((result["headlines"],result["findings"]),(0,0))
        self.assertEqual(self.store.seen_item("https://example.test/tool")["source_url"],self.api["url"])

    def test_previously_visible_finding_is_not_reclassified_by_recovery(self):
        self.respond(self.fresh);self.assertEqual(self.scan(self.api)["findings"],1)
        before=self.store.dashboard_data()["findings"]
        self.respond(self.old,title="Changed title after the original finding")
        self.assertEqual(self.scan(self.api)["stale"],1)
        self.respond(self.fresh,title="Changed title after the original finding")
        self.assertEqual(self.scan(self.api)["updated"],0)
        self.assertEqual(self.store.dashboard_data()["findings"],before)
