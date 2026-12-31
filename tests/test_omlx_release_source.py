"""Apple Silicon inference release source follows only exact stable oMLX tags."""
import re
import unittest
from datetime import timedelta
from pathlib import Path
from franky.scanner import load_sources,run_scan
from franky.fetcher import FetchResult
from .helpers import FIXED_NOW,FIXED_TODAY,temp_store,rss

ROOT=Path(__file__).resolve().parents[1]
BASE="https://github.com/jundot/omlx/releases/tag/"

class OMLXReleaseSource(unittest.TestCase):
    def source(self):
        rows=[s for s in load_sources(ROOT/"config"/"sources.json") if s["name"]=="oMLX Releases"]
        self.assertEqual(len(rows),1)
        return rows[0]

    def test_official_stable_feed_scope(self):
        s=self.source()
        self.assertEqual(s["url"],"https://github.com/jundot/omlx/releases.atom")
        self.assertEqual((s["desk"],s["trust_tier"],s["cadence_hours"],s["max_items"]),("Releases","Tier 1",24,6))
        self.assertTrue(s["wire_only"]);self.assertFalse(s["read_articles"])
        self.assertIsNone(re.search(s["exclude_title_pattern"],"0.8.9"))
        for title in ("0.8.10.dev1","0.8.6rc1","0.8.6rc2","Nightly","Build 73"):
            self.assertIsNotNone(re.search(s["exclude_title_pattern"],title))
        self.assertIsNotNone(re.fullmatch(s["feed_link_pattern"],BASE+"v0.8.9"))
        for url in (BASE+"v0.8.10.dev1",BASE+"v0.8.6rc1","https://github.com/other/omlx/releases/tag/v0.8.9"):
            self.assertIsNone(re.fullmatch(s["feed_link_pattern"],url))

    def test_dev_rc_wrong_repo_and_stable_cap_no_article_requests(self):
        s=dict(self.source(),max_items=2);store=temp_store(self);when="Tue, 03 Nov 2026 10:00:00 GMT"
        xml=rss(("0.8.10.dev1",BASE+"v0.8.10.dev1",when,"Development"),
                ("0.8.6rc2",BASE+"v0.8.6rc2",when,"Candidate"),
                ("0.9.9","https://github.com/other/omlx/releases/tag/v0.9.9",when,"Wrong repository"),
                ("0.8.9",BASE+"v0.8.9",when,"Stable"),("0.8.8",BASE+"v0.8.8",when,"Stable"))
        class Replay:
            def __init__(self):self.calls=[]
            def get(self,url,**kw):
                self.calls.append(url)
                if url!=s["url"]:raise AssertionError("Unexpected request")
                return FetchResult(url,url,200,xml)
        f=Replay();a=run_scan(store,[s],fetcher=f,now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((a["headlines"],a["findings"],a["watchlist"]),(2,0,0))
        with store.reader() as conn:self.assertEqual({r["url"]:r["headline"] for r in conn.execute("SELECT url,headline FROM headlines")},
            {BASE+"v0.8.9":"oMLX 0.8.9",BASE+"v0.8.8":"oMLX 0.8.8"})
        b=run_scan(store,[s],fetcher=f,now=FIXED_NOW+timedelta(days=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual((b["headlines"],b["findings"],b["updated"]),(0,0,0))
        self.assertEqual(f.calls,[s["url"],s["url"]])
