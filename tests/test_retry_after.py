"""Server Retry-After is a minimum delay, including robots and future scan scheduling."""
import json
import unittest
from datetime import timedelta
from email.utils import format_datetime

from franky.fetcher import FetchError
from franky.scanner import run_scan
from .helpers import FIXED_NOW, FakeSite, quick_fetcher, source_for, temp_store


class RetryAfter(unittest.TestCase):
    def setUp(self):
        self.site = FakeSite({"/robots.txt": "User-agent: *\nAllow: /\n"})
        self.addCleanup(self.site.close)

    def fetcher(self, at=FIXED_NOW, **overrides):
        fetcher = quick_fetcher(**overrides)
        fetcher.clock = lambda: at
        return fetcher

    def test_long_retry_after_defers_without_a_premature_second_request(self):
        self.site.routes["/slow"] = (429, "wait", {"Retry-After": "9999"})
        fetcher = self.fetcher(attempts=3, max_delay=60)
        with self.assertRaises(FetchError) as ctx:
            fetcher.get(self.site.base + "/slow")
        self.assertEqual(ctx.exception.status, 429)
        self.assertEqual(self.site.hits("/slow"), 1)
        self.assertEqual(ctx.exception.retry_not_before, "2026-11-04T14:46:39Z")
        self.assertEqual(fetcher.recorded_sleeps, [])
        self.site.routes["/sibling"] = "ok"
        with self.assertRaises(FetchError):
            fetcher.get(self.site.base + "/sibling")
        self.assertEqual(self.site.hits("/sibling"), 0)

    def test_http_date_retry_after_waits_then_retries(self):
        future = format_datetime(FIXED_NOW + timedelta(seconds=7), usegmt=True)
        calls = []
        def response(_):
            calls.append(1)
            return (503, "busy", {"Retry-After": future}) if len(calls) == 1 else (200, "ok", {})
        self.site.routes["/date"] = response
        fetcher = self.fetcher()
        result = fetcher.get(self.site.base + "/date")
        self.assertEqual((result.text, result.attempts), ("ok", 2))
        self.assertEqual(fetcher.recorded_sleeps, [7])

    def test_robots_rate_limit_does_not_become_allow_all(self):
        self.site.routes["/robots.txt"] = (429, "wait", {"Retry-After": "3600"})
        self.site.routes["/page"] = "would have been read"
        self.site.routes["/other"] = "would have been read"
        fetcher = self.fetcher()
        for path in ("/page", "/other"):
            with self.assertRaises(FetchError) as ctx:
                fetcher.get(self.site.base + path)
            self.assertEqual(ctx.exception.status, 429)
            self.assertEqual(ctx.exception.retry_not_before, "2026-11-04T13:00:00Z")
        self.assertEqual(self.site.hits("/robots.txt"), 1)
        self.assertEqual(self.site.hits("/page"), 0)
        self.assertEqual(self.site.hits("/other"), 0)

    def test_robots_off_domain_redirect_is_not_assumed_permission(self):
        other = FakeSite({"/robots.txt": "User-agent: *\nAllow: /\n"})
        self.addCleanup(other.close)
        target = "http://localhost:%d/robots.txt" % other.port
        self.site.routes["/robots.txt"] = (302, "", {"Location": target})
        self.site.routes["/page"] = "not checked"
        with self.assertRaises(FetchError):
            self.fetcher().get(self.site.base + "/page", allowed_domain="127.0.0.1")
        self.assertEqual(other.hits("/robots.txt"), 0)
        self.assertEqual(self.site.hits("/page"), 0)

    def test_deadline_survives_scan_and_applies_to_same_authority_even_when_forced(self):
        store = temp_store(self)
        self.site.routes["/a"] = (429, "wait", {"Retry-After": "14400"})
        self.site.routes["/b"] = (200, json.dumps({"hits": []}), {"Content-Type": "application/json"})
        a = source_for(self.site.base + "/a", kind="api", adapter="hacker_news", name="A", cadence_hours=1)
        b = source_for(self.site.base + "/b", kind="api", adapter="hacker_news", name="B", cadence_hours=1)
        first = run_scan(store, [a], fetcher=self.fetcher(), now=FIXED_NOW, today=FIXED_NOW.date())
        self.assertEqual(first["sources"][0]["status"], "error")
        self.assertEqual(store.source_state(a["url"])["retry_not_before"], "2026-11-04T16:00:00Z")
        self.assertIn("retry", store.source_state(a["url"])["detail"].lower())
        # Keep the static contract stable; source detail explains the deadline.
        self.assertNotIn("retry_not_before", store.dashboard_data()["sources"][0])
        earlier = FIXED_NOW + timedelta(hours=3)
        result = run_scan(store, [a,b], fetcher=self.fetcher(earlier), now=earlier, today=earlier.date(), force=True)
        self.assertEqual(result["status"], "nothing_due")
        self.assertEqual(self.site.hits("/a"), 1)
        self.assertEqual(self.site.hits("/b"), 0)
        self.assertTrue(all("retry" in source["detail"].lower() for source in result["sources"]))
        self.site.routes["/a"] = (200, json.dumps({"hits": []}), {"Content-Type": "application/json"})
        due = FIXED_NOW + timedelta(hours=4)
        next_result = run_scan(store, [a,b], fetcher=self.fetcher(due), now=due, today=due.date())
        self.assertEqual([r["status"] for r in next_result["sources"]], ["ok", "ok"])
        self.assertEqual(store.source_state(a["url"]).get("retry_not_before"), None)

    def test_redirect_retry_after_is_enforced_without_following_early(self):
        self.site.routes["/hop"] = (302, "", {"Location": self.site.base + "/next", "Retry-After": "120"})
        self.site.routes["/next"] = "ok"
        fetcher = self.fetcher(max_delay=60)
        with self.assertRaises(FetchError) as caught:
            fetcher.get(self.site.base + "/hop")
        self.assertEqual(self.site.hits("/hop"), 1)
        self.assertEqual(self.site.hits("/next"), 0)
        self.assertEqual(caught.exception.retry_not_before, "2026-11-04T12:02:00Z")
        self.assertEqual(fetcher.recorded_sleeps, [])

    def test_redirect_short_delay_is_honored(self):
        self.site.routes["/hop"] = (302, "", {"Location": self.site.base + "/next", "Retry-After": "3"})
        self.site.routes["/next"] = "ok"
        fetcher = self.fetcher()
        self.assertEqual(fetcher.get(self.site.base + "/hop").text, "ok")
        self.assertEqual(fetcher.recorded_sleeps, [3])

    def test_old_state_migrates_without_losing_source_record_or_public_schema(self):
        import sqlite3
        import tempfile
        from pathlib import Path
        from franky.store import Store
        from franky import DATA_SCHEMA_VERSION
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            conn = sqlite3.connect(str(path / "franky.sqlite3"))
            try:
                conn.execute("""CREATE TABLE source_state (
                  url TEXT PRIMARY KEY,name TEXT NOT NULL,status TEXT,detail TEXT,last_checked TEXT,
                  last_success TEXT,etag TEXT,last_modified TEXT,consecutive_failures INTEGER DEFAULT 0,
                  circuit_open_until TEXT,items_seen INTEGER DEFAULT 0,items_emitted INTEGER DEFAULT 0
                )""")
                conn.execute("INSERT INTO source_state(url,name,status,detail,consecutive_failures) VALUES(?,?,?,?,?)",
                             ("https://example.test/feed", "Example", "error", "original error", 2))
                conn.commit()
            finally:
                conn.close()
            store = Store(path)
            row = store.source_state("https://example.test/feed")
            self.assertEqual((row["status"], row["detail"], row["consecutive_failures"]), ("error", "original error", 2))
            self.assertIsNone(row["retry_not_before"])
            public = store.dashboard_data()
            self.assertEqual(public["schema_version"], DATA_SCHEMA_VERSION)
            self.assertNotIn("retry_not_before", public["sources"][0])

    def test_healthy_other_authority_continues_and_reports_server_deferral(self):
        other = FakeSite({"/robots.txt":"User-agent: *\nAllow: /\n","/healthy":(200,json.dumps({"hits":[]}),{"Content-Type":"application/json"})})
        self.addCleanup(other.close)
        store = temp_store(self)
        self.site.routes["/a"] = (429, "wait", {"Retry-After": "14400"})
        a = source_for(self.site.base+"/a", kind="api", adapter="hacker_news", name="A", cadence_hours=1)
        b = source_for(other.base+"/healthy", kind="api", adapter="hacker_news", name="Healthy", cadence_hours=1)
        run_scan(store,[a],fetcher=self.fetcher(),now=FIXED_NOW,today=FIXED_NOW.date())
        later=FIXED_NOW+timedelta(hours=3)
        result=run_scan(store,[a,b],fetcher=self.fetcher(later),now=later,today=later.date())
        self.assertEqual(other.hits("/healthy"),1)
        self.assertEqual(self.site.hits("/a"),1)
        self.assertIn("1 source deferred by server Retry-After",result["summary"])

    def test_same_origin_redirect_cannot_bypass_robots_path(self):
        from franky.fetcher import RobotsBlocked
        self.site.routes["/robots.txt"] = "User-agent: *\nDisallow: /blocked\n"
        self.site.routes["/start"] = (302, "", {"Location": self.site.base + "/blocked"})
        self.site.routes["/blocked"] = "must not read"
        with self.assertRaises(RobotsBlocked):
            self.fetcher().get(self.site.base + "/start", allowed_domain="127.0.0.1")
        self.assertEqual(self.site.hits("/robots.txt"), 1)
        self.assertEqual(self.site.hits("/blocked"), 0)

    def test_redirect_new_authority_requires_its_own_robots_check(self):
        from franky.fetcher import RobotsBlocked
        other = FakeSite({"/robots.txt": "User-agent: *\nDisallow: /blocked\n", "/blocked": "must not read"})
        self.addCleanup(other.close)
        self.site.routes["/start"] = (302, "", {"Location": other.base + "/blocked"})
        with self.assertRaises(RobotsBlocked):
            self.fetcher().get(self.site.base+"/start", allowed_domain="127.0.0.1")
        self.assertEqual(other.hits("/robots.txt"), 1)
        self.assertEqual(other.hits("/blocked"), 0)

    def test_final_authority_rate_limit_defers_both_requested_and_final_authority(self):
        other = FakeSite({"/robots.txt":"User-agent: *\nAllow: /\n", "/slow":(429,"wait",{"Retry-After":"120"}),
                          "/sibling":"must not read"})
        self.addCleanup(other.close)
        self.site.routes["/start"] = (302, "", {"Location": other.base+"/slow"})
        self.site.routes["/sibling"] = "must not read"
        fetcher = self.fetcher(max_delay=60)
        with self.assertRaises(FetchError):
            fetcher.get(self.site.base+"/start",allowed_domain="127.0.0.1")
        for url in (self.site.base+"/sibling",other.base+"/sibling"):
            with self.assertRaises(FetchError):
                fetcher.get(url,allowed_domain="127.0.0.1")
        self.assertEqual(other.hits("/slow"),1)
        self.assertEqual(self.site.hits("/sibling"),0)
        self.assertEqual(other.hits("/sibling"),0)

    def test_partial_feed_article_retry_deadline_is_not_lost(self):
        from .helpers import rss, FEED_HEADERS
        store = temp_store(self)
        base = self.site.base
        date = "Wed, 04 Nov 2026 10:00:00 GMT"
        self.site.routes["/feed"] = (200, rss(
            ("A local agent", base+"/article", date, "Short summary"),
            ("A second agent", base+"/second", date, "Another short summary"),
        ), FEED_HEADERS)
        self.site.routes["/article"] = (429,"wait",{"Retry-After":"14400"})
        self.site.routes["/second"] = "would not read before server deadline"
        source = source_for(base+"/feed", kind="feed", name="Partial", cadence_hours=1, read_articles=True)
        first = run_scan(store,[source],fetcher=self.fetcher(),now=FIXED_NOW,today=FIXED_NOW.date())
        self.assertEqual(first["sources"][0]["status"],"ok")
        self.assertIn("Retry-After",first["sources"][0]["detail"])
        self.assertEqual(self.site.hits("/article"),1)
        self.assertEqual(self.site.hits("/second"),0)
        self.assertEqual(store.source_state(source["url"])["retry_not_before"], "2026-11-04T16:00:00Z")
        later=FIXED_NOW+timedelta(hours=3)
        res=run_scan(store,[source],fetcher=self.fetcher(later),now=later,today=later.date(),force=True)
        self.assertEqual(res["status"],"nothing_due")
        self.assertEqual(self.site.hits("/feed"),1)

    def test_robots_429_without_retry_header_still_blocks_same_origin_for_scan(self):
        self.site.routes["/robots.txt"] = (429,"wait",{})
        self.site.routes["/page"]="must not read"
        fetcher=self.fetcher()
        for _ in range(2):
            with self.assertRaises(FetchError) as caught:
                fetcher.get(self.site.base+"/page")
            self.assertEqual(caught.exception.status,429)
        self.assertEqual(self.site.hits("/robots.txt"),1)
        self.assertEqual(self.site.hits("/page"),0)
