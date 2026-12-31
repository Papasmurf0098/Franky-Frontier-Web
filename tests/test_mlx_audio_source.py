"""A bounded, first-party release feed for practical local speech tooling."""
import unittest
from datetime import timedelta
from pathlib import Path

from franky.scanner import load_sources, run_scan
from .helpers import FEED_HEADERS, FIXED_NOW, FIXED_TODAY, FakeSite, quick_fetcher, rss, temp_store

REPO = Path(__file__).resolve().parent.parent


class MLXAudioSource(unittest.TestCase):
    def test_canonical_feed_is_wire_only_and_bounded(self):
        sources = load_sources(REPO / "config" / "sources.json")
        rows = [s for s in sources if s["name"] == "MLX Audio Releases"]
        self.assertEqual(len(rows), 1)
        source = rows[0]
        self.assertEqual(source["url"], "https://github.com/Neywa-Labs/mlx-audio/releases.atom")
        self.assertEqual(source["desk"], "Releases")
        self.assertTrue(source["wire_only"])
        self.assertEqual(source["cadence_hours"], 24)
        self.assertEqual(source["max_items"], 10)
        self.assertEqual(source["trust_tier"], "Tier 1")
        self.assertNotIn("headers", source)

    def test_release_fixture_drops_prerelease_and_old_items_without_scoring_or_page_reads(self):
        sources = load_sources(REPO / "config" / "sources.json")
        source = next(s for s in sources if s["name"] == "MLX Audio Releases")
        store = temp_store(self)
        site = FakeSite({"/robots.txt": (200, "User-agent: *\nAllow: /\n", {"Content-Type": "text/plain"})})
        self.addCleanup(site.close)
        release_paths = ["/tag/stable%d" % i for i in range(5)]
        entries = [("v0.1.%d" % i, site.base + path, "Tue, 03 Nov 2026 10:00:00 GMT", "Short") for i,path in enumerate(release_paths)]
        entries += [
            ("v0.2.0-rc1", site.base + "/tag/rc", "Tue, 03 Nov 2026 11:00:00 GMT", "Preview"),
            ("v0.0.1", site.base + "/tag/old", "Mon, 03 Aug 2026 10:00:00 GMT", "Old")]
        site.routes["/release.atom"] = (200, rss(*entries), FEED_HEADERS)
        local = dict(source, url=site.base+"/release.atom")
        result = run_scan(store,[local],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((result["headlines"],result["findings"],result["watchlist"]),(5,0,0))
        with store.reader() as conn:
            headlines=conn.execute("SELECT headline, url, desk FROM headlines").fetchall()
            self.assertEqual({r["url"] for r in headlines},{site.base+path for path in release_paths})
            self.assertTrue(all(r["headline"].startswith("MLX Audio ") and r["desk"]=="Releases" for r in headlines))
        self.assertTrue(all(site.hits(path)==0 for path in release_paths+["/tag/rc","/tag/old"]))
        again=run_scan(store,[local],now=FIXED_NOW+timedelta(days=1,minutes=1),today=FIXED_TODAY+timedelta(days=1),fetcher=quick_fetcher())
        self.assertEqual((again["headlines"],again["findings"],again["watchlist"]),(0,0,0))
