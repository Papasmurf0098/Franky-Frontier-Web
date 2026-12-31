"""Scoped stable Qwen Code release channel excludes nightly and preview releases."""
import re
import unittest
from datetime import timedelta
from pathlib import Path
from franky.scanner import load_sources,run_scan
from franky.fetcher import FetchResult
from .helpers import FIXED_NOW,FIXED_TODAY,temp_store,rss

ROOT=Path(__file__).resolve().parents[1]
BASE="https://github.com/QwenLM/qwen-code/releases/tag/"

class QwenCodeReleaseSource(unittest.TestCase):
    def source(self):
        rows=[s for s in load_sources(ROOT/"config"/"sources.json") if s["name"]=="Qwen Code Releases"]
        self.assertEqual(len(rows),1)
        return rows[0]

    def test_official_stable_feed_scope(self):
        s=self.source()
        self.assertEqual(s["url"],"https://github.com/QwenLM/qwen-code/releases.atom")
        self.assertEqual((s["desk"],s["trust_tier"],s["cadence_hours"],s["max_items"]),("Releases","Tier 1",24,3))
        self.assertTrue(s["wire_only"]);self.assertFalse(s["read_articles"])
        self.assertIsNone(re.search(s["exclude_title_pattern"],"Release v0.35.0"))
        for title in ("Release v0.35.1-nightly.20261230.abcdef","Release v0.35.0rc1","Release v0.35.0rc2","0.35.0","Nightly","Build 73"):
            self.assertIsNotNone(re.search(s["exclude_title_pattern"],title))
        self.assertIsNotNone(re.fullmatch(s["feed_link_pattern"],BASE+"v0.35.0"))
        for url in (BASE+"v0.35.1-nightly.20261230.abcdef",BASE+"v0.35.0rc1","https://github.com/other/qwen-code/releases/tag/v0.35.0"):
            self.assertIsNone(re.fullmatch(s["feed_link_pattern"],url))

    def test_dev_rc_wrong_repo_and_stable_cap_no_article_requests(self):
        s=dict(self.source(),max_items=2);store=temp_store(self);when="Tue, 03 Nov 2026 10:00:00 GMT"
        xml=rss(("Release v0.35.1-nightly.20261230.abcdef",BASE+"v0.35.1-nightly.20261230.abcdef",when,"Development"),
                ("Release v0.35.0rc2",BASE+"v0.35.0rc2",when,"Candidate"),
                ("Release v0.9.9","https://github.com/other/qwen-code/releases/tag/v0.9.9",when,"Wrong repository"),
                ("Release v0.35.0",BASE+"v0.35.0",when,"Stable"),("Release v0.34.0",BASE+"v0.34.0",when,"Stable"))
        class Replay:
            def __init__(self):self.calls=[]
            def get(self,url,**kw):
                self.calls.append(url)
                if url!=s["url"]:raise AssertionError("Unexpected request")
                return FetchResult(url,url,200,xml)
        f=Replay();a=run_scan(store,[s],fetcher=f,now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((a["headlines"],a["findings"],a["watchlist"]),(2,0,0))
        with store.reader() as conn:self.assertEqual({r["url"]:r["headline"] for r in conn.execute("SELECT url,headline FROM headlines")},
            {BASE+"v0.35.0":"Qwen Code Release v0.35.0",BASE+"v0.34.0":"Qwen Code Release v0.34.0"})
        b=run_scan(store,[s],fetcher=f,now=FIXED_NOW+timedelta(days=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual((b["headlines"],b["findings"],b["updated"]),(0,0,0))
        self.assertEqual(f.calls,[s["url"],s["url"]])

    def test_atom_modified_only_remains_distinct_from_publication(self):
        s=dict(self.source(),max_items=1);store=temp_store(self)
        xml="""<feed xmlns="http://www.w3.org/2005/Atom">
          <entry><title>Release v0.35.0</title><link href="https://github.com/QwenLM/qwen-code/releases/tag/v0.35.0"/><updated>2026-11-03T10:00:00Z</updated><content>Stable release</content></entry>
          <entry><title>Release v0.35.1-preview.0</title><link href="https://github.com/QwenLM/qwen-code/releases/tag/v0.35.1-preview.0"/><updated>2026-11-03T12:00:00Z</updated><content>Candidate</content></entry>
        </feed>"""
        class Replay:
            def get(self,url,**kw):
                self_outer.assertEqual(url,s["url"])
                return FetchResult(url,url,200,xml)
        self_outer=self
        a=run_scan(store,[s],fetcher=Replay(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((a["headlines"],a["findings"]),(1,0))
        with store.reader() as conn:
            row=conn.execute("SELECT * FROM headlines").fetchone()
        self.assertEqual(row["url"],BASE+"v0.35.0")
        self.assertEqual(row["published_at"],"")
        self.assertEqual(row["date"],"")
        self.assertIn("Feed modified 2026-11-03",row["signal"])
