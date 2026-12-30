"""Stable app release titles and exact repository links precede bounded feed selection."""
import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from franky.scanner import ConfigError, load_sources, run_scan
from .helpers import FEED_HEADERS, FIXED_NOW, FIXED_TODAY, FakeSite, quick_fetcher, rss, temp_store
from .test_api_sources import ROBOTS_OK

REPO=Path(__file__).resolve().parents[1]


class PocketPalFeed(unittest.TestCase):
    def source(self):
        rows=[s for s in load_sources(REPO/"config"/"sources.json") if s["name"]=="PocketPal AI Releases"]
        self.assertEqual(len(rows),1)
        return rows[0]

    def test_exact_stable_app_source_and_no_article_reads(self):
        s=self.source()
        self.assertEqual(s["url"],"https://github.com/a-ghorbani/pocketpal-ai/releases.atom")
        self.assertEqual((s["desk"],s["trust_tier"],s["cadence_hours"],s["max_items"]),("Releases","Tier 1",24,6))
        self.assertTrue(s["wire_only"]);self.assertFalse(s["read_articles"])
        self.assertIsNotNone(re.fullmatch(s["feed_link_pattern"],"https://github.com/a-ghorbani/pocketpal-ai/releases/tag/v1.25.1"))
        self.assertIsNone(re.fullmatch(s["feed_link_pattern"],"https://github.com/other/pocketpal-ai/releases/tag/v1.25.1"))

    def test_dependency_preview_and_other_repo_cannot_spend_app_cap(self):
        s=self.source();store=temp_store(self);site=FakeSite(dict(ROBOTS_OK));self.addCleanup(site.close)
        path=site.base+"/a-ghorbani/pocketpal-ai/releases/tag/"
        old="Tue, 03 Nov 2026 10:00:00 GMT";new="Tue, 03 Nov 2026 11:00:00 GMT"
        entries=[
            ("Release deps-1.24.3",path+"deps-1.24.3",new,"Not an app release"),
            ("Release v1.26.0-rc1",path+"v1.26.0-rc1",new,"Preview"),
            ("Release v9.0.0",site.base+"/other/pocketpal-ai/releases/tag/v9.0.0",new,"Wrong repository"),
            ("Release v1.25.1",path+"v1.25.1",old,"Stable app"),
            ("v1.25.0",path+"v1.25.0",old,"Stable app")]
        site.routes["/releases.atom"]=(200,rss(*entries),FEED_HEADERS)
        local=dict(s,url=site.base+"/releases.atom",feed_link_pattern=re.escape(path)+r"v\d+\.\d+\.\d+",max_items=2)
        first=run_scan(store,[local],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((first["headlines"],first["findings"],first["watchlist"]),(2,0,0))
        with store.reader() as conn:self.assertEqual({r[0] for r in conn.execute("SELECT url FROM headlines")},{path+"v1.25.1",path+"v1.25.0"})
        self.assertEqual({p for p,_ in site.requests},{"/robots.txt","/releases.atom"})

    def test_readable_but_entirely_filtered_feed_is_not_a_failure(self):
        s=self.source();store=temp_store(self);site=FakeSite(dict(ROBOTS_OK));self.addCleanup(site.close)
        path=site.base+"/a-ghorbani/pocketpal-ai/releases/tag/"
        site.routes["/releases.atom"]=(200,rss(("Release v1.26.0-rc1",path+"v1.26.0-rc1","Tue, 03 Nov 2026 11:00:00 GMT","Preview")),FEED_HEADERS)
        local=dict(s,url=site.base+"/releases.atom",feed_link_pattern=re.escape(path)+r"v\d+\.\d+\.\d+")
        first=run_scan(store,[local],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(first["headlines"],0)
        with store.reader() as conn:
            row=conn.execute("SELECT status,consecutive_failures FROM source_state").fetchone()
            self.assertEqual(tuple(row),("ok",0))

    def test_invalid_or_misplaced_link_pattern_rejected(self):
        s=self.source()
        for changes in [{"feed_link_pattern":"("},{"feed_link_pattern":42},{"kind":"api","adapter":"hacker_news"}]:
            with self.subTest(changes=changes),TemporaryDirectory() as tmp:
                file=Path(tmp)/"sources.json";file.write_text(json.dumps({"sources":[dict(s,**changes)]}))
                with self.assertRaises(ConfigError):load_sources(file)
