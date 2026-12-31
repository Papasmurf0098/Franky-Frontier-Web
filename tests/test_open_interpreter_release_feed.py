"""Follow stable Rust runtime tags, not classic Python or workstation artifacts."""
import re
import unittest
from datetime import timedelta
from pathlib import Path
from franky.scanner import load_sources, run_scan
from franky.fetcher import FetchResult
from .helpers import FIXED_NOW,FIXED_TODAY,temp_store,rss

ROOT=Path(__file__).resolve().parents[1]
BASE="https://github.com/openinterpreter/openinterpreter/releases/tag/"

class OpenInterpreterReleaseFeed(unittest.TestCase):
    def source(self):
        rows=[s for s in load_sources(ROOT/"config"/"sources.json") if s["name"]=="Open Interpreter Rust Releases"]
        self.assertEqual(len(rows),1)
        return rows[0]

    def test_exact_rust_channel_and_bounded_cadence(self):
        source=self.source()
        self.assertEqual(source["url"],"https://github.com/openinterpreter/openinterpreter/releases.atom")
        self.assertEqual((source["desk"],source["trust_tier"],source["cadence_hours"],source["max_items"]),("Releases","Tier 1",24,6))
        self.assertTrue(source["wire_only"]);self.assertFalse(source["read_articles"])
        self.assertEqual(source["title_prefix"],"Open Interpreter ")
        for title in ("Open Interpreter 0.0.71","rust-v0.0.69"):
            self.assertIsNone(re.search(source["exclude_title_pattern"],title))
        for title in ("Open Interpreter 0.0.72-beta","rust-v0.0.72-rc1","Classic Python v1.0.0","Workstation v1.0.0"):
            self.assertIsNotNone(re.search(source["exclude_title_pattern"],title))
        self.assertIsNotNone(re.fullmatch(source["feed_link_pattern"],BASE+"rust-v0.0.71"))
        for url in (BASE+"v1.0.0",BASE+"rust-v0.0.71-rc1",
                    "https://github.com/openinterpreter/interpreter-workstation/releases/tag/rust-v0.0.71"):
            self.assertIsNone(re.fullmatch(source["feed_link_pattern"],url))

    def test_mixed_titles_are_idempotently_prefixed_and_out_of_scope_entries_cannot_spend_cap(self):
        source=dict(self.source(),max_items=2);store=temp_store(self);when="Tue, 03 Nov 2026 10:00:00 GMT"
        xml=rss(("Open Interpreter 1.0.0",BASE+"v1.0.0",when,"Classic Python"),
                ("rust-v0.0.72-rc1",BASE+"rust-v0.0.72-rc1",when,"Preview"),
                ("Open Interpreter 0.0.72","https://github.com/openinterpreter/interpreter-workstation/releases/tag/rust-v0.0.72",when,"Different repository"),
                ("Open Interpreter 0.0.71",BASE+"rust-v0.0.71",when,"Stable Rust"),
                ("rust-v0.0.69",BASE+"rust-v0.0.69",when,"Stable Rust"))
        class Replay:
            def __init__(self):self.calls=[]
            def get(self,url,**kw):
                self.calls.append(url)
                if url!=source["url"]:raise AssertionError("Unexpected article request")
                return FetchResult(url,url,200,xml)
        fetch=Replay();a=run_scan(store,[source],fetcher=fetch,now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((a["headlines"],a["findings"],a["watchlist"]),(2,0,0))
        with store.reader() as conn:
            rows={r["url"]:r["headline"] for r in conn.execute("SELECT url,headline FROM headlines")}
        self.assertEqual(rows,{BASE+"rust-v0.0.71":"Open Interpreter 0.0.71",BASE+"rust-v0.0.69":"Open Interpreter rust-v0.0.69"})
        b=run_scan(store,[source],fetcher=fetch,now=FIXED_NOW+timedelta(days=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual((b["headlines"],b["findings"],b["updated"]),(0,0,0))
        self.assertEqual(fetch.calls,[source["url"],source["url"]])
