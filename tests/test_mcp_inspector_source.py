"""The official MCP Inspector release feed is bounded and Wire-only."""
import unittest
from datetime import timedelta
from pathlib import Path

from franky.scanner import load_sources, run_scan
from .helpers import FEED_HEADERS, FIXED_NOW, FIXED_TODAY, FakeSite, quick_fetcher, rss, temp_store
from .test_api_sources import ROBOTS_OK

REPO=Path(__file__).resolve().parents[1]


class MCPInspectorSource(unittest.TestCase):
    def test_exact_first_party_source_and_no_new_account_or_article_fetch(self):
        sources=load_sources(REPO/"config"/"sources.json")
        rows=[s for s in sources if s["name"]=="MCP Inspector Releases"]
        self.assertEqual(len(rows),1)
        s=rows[0]
        self.assertEqual(s["url"],"https://github.com/modelcontextprotocol/inspector/releases.atom")
        self.assertEqual((s["desk"],s["trust_tier"],s["cadence_hours"],s["max_items"]),("Releases","Tier 1",24,6))
        self.assertTrue(s["wire_only"]);self.assertFalse(s["read_articles"]);self.assertNotIn("headers",s)

    def test_stable_v1_v2_releases_retained_separately_without_preview_or_score(self):
        s=next(s for s in load_sources(REPO/"config"/"sources.json") if s["name"]=="MCP Inspector Releases")
        store=temp_store(self);site=FakeSite(dict(ROBOTS_OK));self.addCleanup(site.close)
        versions=["v2.5.0","v1.9.8","v2.4.1","v1.9.7","v2.4.0","v2.3.9","v2.3.8"]
        entries=[(v,site.base+"/tag/"+v,"Tue, 03 Nov 2026 10:00:00 GMT","Stable release") for v in versions]
        entries.insert(0,("v2.6.0-rc1",site.base+"/preview","Tue, 03 Nov 2026 11:00:00 GMT","Preview"))
        site.routes["/releases.atom"]=(200,rss(*entries),FEED_HEADERS)
        local=dict(s,url=site.base+"/releases.atom")
        first=run_scan(store,[local],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((first["headlines"],first["findings"],first["watchlist"]),(6,0,0))
        with store.reader() as conn:
            urls={row["url"] for row in conn.execute("SELECT url FROM headlines")}
        self.assertEqual(urls,{site.base+"/tag/"+v for v in versions[:6]})
        self.assertEqual({path for path,_ in site.requests},{"/robots.txt","/releases.atom"})
        again=run_scan(store,[local],fetcher=quick_fetcher(),now=FIXED_NOW+timedelta(days=1,minutes=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual((again["headlines"],again["findings"],again["updated"]),(0,0,0))
