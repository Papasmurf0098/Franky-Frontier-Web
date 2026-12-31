"""Piper's official account-free release feed supplies bounded Wire context."""
import unittest
from datetime import timedelta
from pathlib import Path

from franky.scanner import load_sources, run_scan
from .helpers import FEED_HEADERS, FIXED_NOW, FIXED_TODAY, FakeSite, quick_fetcher, rss, temp_store
from .test_api_sources import ROBOTS_OK


class PiperSource(unittest.TestCase):
    def config(self):
        rows=[s for s in load_sources(Path(__file__).resolve().parents[1]/"config"/"sources.json") if s["name"]=="Piper Releases"]
        self.assertEqual(len(rows),1)
        return rows[0]

    def test_exact_official_release_channel_no_article_fetch_and_bounded(self):
        s=self.config()
        self.assertEqual(s["url"],"https://github.com/OHF-Voice/piper1-gpl/releases.atom")
        self.assertEqual((s["desk"],s["trust_tier"],s["cadence_hours"],s["max_items"]),("Releases","Tier 1",24,6))
        self.assertTrue(s["wire_only"])
        self.assertFalse(s["read_articles"])
        self.assertNotIn("headers",s)

    def test_stable_releases_remain_distinct_and_replay_is_quiet(self):
        s=self.config()
        store=temp_store(self);site=FakeSite(dict(ROBOTS_OK));self.addCleanup(site.close)
        versions=["v1.9.3","v1.9.2","v1.9.1","v1.9.0","v1.8.0","v1.7.0","v1.6.1"]
        entries=[(v,site.base+"/tag/"+v,"Tue, 03 Nov 2026 10:00:00 GMT","Stable TTS release") for v in versions]
        entries.insert(0,("v1.10.0-rc1",site.base+"/preview","Tue, 03 Nov 2026 11:00:00 GMT","Preview"))
        site.routes["/releases.atom"]=(200,rss(*entries),FEED_HEADERS)
        local=dict(s,url=site.base+"/releases.atom")
        first=run_scan(store,[local],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((first["headlines"],first["findings"],first["watchlist"]),(6,0,0))
        with store.reader() as conn:
            rows=list(conn.execute("SELECT url, headline FROM headlines"))
        self.assertEqual({row["url"] for row in rows},{site.base+"/tag/"+v for v in versions[:6]})
        self.assertTrue(all(row["headline"].startswith("Piper ") for row in rows))
        self.assertEqual({path for path,_ in site.requests},{"/robots.txt","/releases.atom"})
        again=run_scan(store,[local],fetcher=quick_fetcher(),now=FIXED_NOW+timedelta(days=1,minutes=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual((again["headlines"],again["findings"],again["updated"]),(0,0,0))
