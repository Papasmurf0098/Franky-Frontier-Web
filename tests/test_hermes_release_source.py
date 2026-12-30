"""Stable latest release API avoids noisy daily canary feeds."""
import json
import unittest
from datetime import timedelta
from pathlib import Path

from franky import adapters
from franky.scanner import load_sources, run_scan
from .helpers import FIXED_NOW, FIXED_TODAY, FakeSite, quick_fetcher, temp_store
from .test_api_sources import ROBOTS_OK

def release(**overrides):
    row={"tag_name":"v1.2.3","html_url":"https://github.com/NousResearch/hermes-agent/releases/tag/v1.2.3",
         "draft":False,"prerelease":False,"published_at":"2026-11-03T14:00:00Z","created_at":"2026-10-01T12:00:00Z",
         "body":"Stable release notes. https://example.test/external"}
    row.update(overrides);return row


class HermesReleaseSource(unittest.TestCase):
    def test_exact_published_stable_release_and_no_external_article_fetch(self):
        rows=adapters.github_hermes_release(release())
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["title"],"Hermes Agent v1.2.3")
        self.assertEqual(rows[0]["published"],"2026-11-03")
        self.assertEqual(rows[0]["published_at"],"2026-11-03T14:00:00Z")
        self.assertEqual(rows[0]["strength"],0)
        self.assertNotIn("example.test",rows[0]["summary"])
        self.assertEqual(rows[0]["link"],release()["html_url"])
        lower=adapters.github_hermes_release(release(html_url="https://github.com/nousresearch/hermes-agent/releases/tag/v1.2.3"))
        self.assertEqual(lower[0]["link"],rows[0]["link"])

    def test_reject_unverified_identity_or_publication(self):
        for bad in [
            {"draft":True},{"prerelease":True},{"draft":None},{"prerelease":None},
            {"tag_name":"canary.v1.2.3","html_url":"https://github.com/NousResearch/hermes-agent/releases/tag/canary.v1.2.3"},
            {"html_url":"https://github.com/Other/hermes-agent/releases/tag/v1.2.3"},
            {"html_url":"https://github.com/NousResearch/hermes-agent/releases/tag/v1.2.4"},
            {"html_url":"https://github.com/NousResearch/hermes-agent/releases/tag/v1.2.3?ref=other"},
            {"published_at":"2026-02-30T12:00:00Z"},{"published_at":"2026-11-03T14:00:00"},{"published_at":None}
        ]:
            with self.subTest(bad=bad):self.assertEqual(adapters.github_hermes_release(release(**bad)),[])
        with self.assertRaises(adapters.AdapterError):adapters.github_hermes_release([])

    def test_latest_api_source_bounded_wire_only_replay(self):
        source=next(s for s in load_sources(Path(__file__).resolve().parents[1]/"config"/"sources.json") if s["name"]=="Hermes Agent Stable Releases")
        self.assertEqual(source["url"],"https://api.github.com/repos/NousResearch/hermes-agent/releases/latest")
        self.assertEqual((source["kind"],source["adapter"],source["max_items"],source["cadence_hours"]),("api","github_hermes_release",1,24))
        self.assertTrue(source["wire_only"]);self.assertFalse(source["read_articles"])
        store=temp_store(self);site=FakeSite(dict(ROBOTS_OK));self.addCleanup(site.close)
        site.routes["/release.json"]=(200,json.dumps(release()),{"Content-Type":"application/json"})
        local=dict(source,url=site.base+"/release.json")
        first=run_scan(store,[local],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((first["headlines"],first["findings"],first["watchlist"]),(1,0,0))
        self.assertEqual({p for p,_ in site.requests},{"/robots.txt","/release.json"})
        second=run_scan(store,[local],fetcher=quick_fetcher(),now=FIXED_NOW+timedelta(days=1,minutes=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual((second["headlines"],second["findings"],second["updated"]),(0,0,0))
        with store.reader() as conn:
            self.assertEqual(conn.execute("SELECT published_at FROM headlines").fetchone()[0],"2026-11-03T14:00:00Z")
