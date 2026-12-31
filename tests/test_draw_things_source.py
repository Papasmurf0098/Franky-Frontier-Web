"""Exact publisher scope, bounded Wire-only feed and deduplicated replay."""
import unittest
from pathlib import Path
from datetime import timedelta
from franky.scanner import load_sources,run_scan
from franky.fetcher import FetchResult
from .helpers import FIXED_NOW,FIXED_TODAY,temp_store,rss
BASE=Path(__file__).resolve().parents[1]
SRC="Draw Things Announcements"
POST="https://releases.drawthings.ai/p/"

class DrawThingsPublisherFeed(unittest.TestCase):
    def test_publisher_feed_is_bounded_and_not_an_exact_product_release_channel(self):
        source=next(s for s in load_sources(BASE/"config/sources.json") if s["name"]==SRC)
        self.assertEqual(source["url"],"https://releases.drawthings.ai/feed")
        self.assertEqual((source["company"],source["desk"],source["trust_tier"],source["cadence_hours"],source["max_items"]),("Draw Things","Builders","Tier 1",24,3))
        self.assertTrue(source["wire_only"]);self.assertFalse(source["read_articles"])
        store=temp_store(self);when="Tue, 03 Nov 2026 10:00:00 GMT"
        xml=rss(("Outside domain","https://example.test/p/other",when,"Not a publisher post"),
                ("Not a post","https://releases.drawthings.ai/about",when,"Not a post"),
                ("Local Code mobile",POST+"local-code-mobile",when,"Product announcement"),
                ("Draw Things images",POST+"draw-things-images?utm_source=rss",when,"Image generation"),
                ("Publisher benchmark",POST+"benchmark",when,"Benchmark article"),
                ("Fourth",POST+"fourth",when,"Beyond cap"))
        class Replay:
            def __init__(self):self.calls=[]
            def get(self,url,**kw):
                self.calls.append(url)
                if url!=source["url"]:raise AssertionError("Unexpected request")
                return FetchResult(url,url,200,xml)
        f=Replay()
        a=run_scan(store,[source],fetcher=f,now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((a["headlines"],a["findings"],a["watchlist"]),(3,0,0))
        with store.reader() as c:
            self.assertEqual({r["url"] for r in c.execute("SELECT url FROM headlines")},{POST+"local-code-mobile",POST+"draw-things-images",POST+"benchmark"})
        b=run_scan(store,[source],fetcher=f,now=FIXED_NOW+timedelta(days=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual(b["headlines"],0);self.assertEqual(f.calls,[source["url"],source["url"]])
