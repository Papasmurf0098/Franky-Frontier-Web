"""AnythingLLM's exact release channel is bounded, stable, and Wire-only."""
import re
import unittest
from datetime import timedelta
from pathlib import Path
from franky.scanner import load_sources, run_scan
from .helpers import FEED_HEADERS, FIXED_NOW, FIXED_TODAY, FakeSite, quick_fetcher, temp_store, rss
from .test_api_sources import ROBOTS_OK

ROOT=Path(__file__).resolve().parents[1]

class AnythingLLMFeed(unittest.TestCase):
    def source(self):
        items=[s for s in load_sources(ROOT/"config"/"sources.json") if s["name"]=="AnythingLLM Releases"]
        self.assertEqual(len(items),1)
        return items[0]

    def test_exact_configured_feed_and_stable_scope(self):
        source=self.source()
        self.assertEqual(source["url"],"https://github.com/Mintplex-Labs/anything-llm/releases.atom")
        self.assertEqual((source["desk"],source["trust_tier"],source["max_items"],source["cadence_hours"]),("Releases","Tier 1",3,24))
        self.assertTrue(source["wire_only"]);self.assertFalse(source["read_articles"])
        pattern=source["feed_link_pattern"]
        self.assertIsNotNone(re.fullmatch(pattern,"https://github.com/Mintplex-Labs/anything-llm/releases/tag/v1.21.0"))
        self.assertIsNone(re.fullmatch(pattern,"https://github.com/other/anything-llm/releases/tag/v1.21.0"))
        for title in ("AnythingLLM v1.21.0","AnythingLLM 1.14.2"):
            self.assertIsNone(re.search(source["exclude_title_pattern"],title))
        for title in ("AnythingLLM v1.22.0-preview","Dependency bundle","AnythingLLM Dev build"):
            self.assertIsNotNone(re.search(source["exclude_title_pattern"],title))

    def test_preview_and_wrong_repo_do_not_displace_app_release_and_repeat_is_quiet(self):
        s=self.source();store=temp_store(self);site=FakeSite(dict(ROBOTS_OK));self.addCleanup(site.close)
        root=site.base+"/Mintplex-Labs/anything-llm/releases/tag/"
        when="Tue, 03 Nov 2026 10:00:00 GMT"
        items=[("AnythingLLM v1.22.0-preview",root+"v1.22.0-preview",when,"Preview"),
               ("AnythingLLM v9.0.0",site.base+"/other/anything-llm/releases/tag/v9.0.0",when,"Unrelated"),
               ("AnythingLLM v1.21.0",root+"v1.21.0",when,"Stable release"),
               ("AnythingLLM 1.20.0",root+"v1.20.0",when,"Stable release")]
        site.routes["/release.atom"]=(200,rss(*items),FEED_HEADERS)
        source=dict(s,url=site.base+"/release.atom",feed_link_pattern=re.escape(root)+r"v\d+\.\d+\.\d+",max_items=2)
        result=run_scan(store,[source],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((result["headlines"],result["findings"],result["watchlist"]),(2,0,0))
        with store.reader() as conn:self.assertEqual({r[0] for r in conn.execute("SELECT url FROM headlines")},{root+"v1.21.0",root+"v1.20.0"})
        self.assertEqual({p for p,_ in site.requests},{"/robots.txt","/release.atom"})
        second=run_scan(store,[source],fetcher=quick_fetcher(),now=FIXED_NOW+timedelta(days=1,minutes=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual((second["headlines"],second["findings"],second["watchlist"]),(0,0,0))
