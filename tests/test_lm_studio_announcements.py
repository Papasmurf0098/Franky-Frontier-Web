"""Official mixed-product blog RSS, not a product-specific changelog."""
import unittest
from pathlib import Path
from datetime import timedelta
from franky.scanner import load_sources, run_scan
from franky.fetcher import FetchResult
from .helpers import FIXED_NOW, FIXED_TODAY, temp_store, rss


class LMStudioAnnouncements(unittest.TestCase):
    def test_exact_feed_scope_and_repeat_without_article_requests(self):
        source=next(s for s in load_sources(Path(__file__).resolve().parents[1]/"config/sources.json") if s["name"]=="LM Studio Announcements")
        self.assertEqual(source["url"],"https://lmstudio.ai/rss.xml")
        self.assertTrue(source["wire_only"]);self.assertFalse(source["read_articles"])
        self.assertEqual(source["cadence_hours"],24);self.assertEqual(source["max_items"],3)
        store=temp_store(self);base="https://lmstudio.ai/"
        day="Wed, 04 Nov 2026 10:00:00 GMT"
        body=rss(("Wrong","https://other.test/blog/fake",day,"fake"),
                 ("Version","https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.4.32",day,"separate listing"),
                 ("Mobile companion",base+"blog/bionic-ios",day,"Synthetic mobile announcement"),
                 ("Desktop host",base+"blog/agent-remote-control",day,"Synthetic host announcement"),
                 ("Benchmarks",base+"blog/example",day,"Synthetic publisher report"),
                 ("Fourth",base+"blog/fourth",day,"Beyond cap"))
        class Replay:
            def __init__(self):self.calls=[]
            def get(self,url,**kwargs):
                self.calls.append(url);assert url==source["url"]
                return FetchResult(url,url,200,body)
        f=Replay();a=run_scan(store,[source],fetcher=f,now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((a["headlines"],a["findings"],a["watchlist"]),(3,0,0))
        with store.reader() as c:
            self.assertEqual({r["url"] for r in c.execute("SELECT url FROM headlines")},{base+"blog/bionic-ios",base+"blog/agent-remote-control",base+"blog/example"})
        b=run_scan(store,[source],fetcher=f,now=FIXED_NOW+timedelta(days=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual(b["headlines"],0);self.assertEqual(f.calls,[source["url"]]*2)
