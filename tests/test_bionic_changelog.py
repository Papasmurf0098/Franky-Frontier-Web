"""Bionic versions are independent of desktop LM Studio build listings."""
import unittest
from pathlib import Path
from datetime import timedelta
from franky.fetcher import FetchResult
from franky.scanner import load_sources, run_scan, ConfigError
from franky.lm_studio_changelog import BIONIC_LISTING, parse_bionic_changelog, parse_changelog
from .helpers import FIXED_NOW, FIXED_TODAY, temp_store
from .test_lm_studio_changelog import card as lm_card, page


def bionic_card(version="1.2.9",day="Nov 4, 2026",href=None,title=None,notes="Synthetic agent fix.",blocks=None):
    href=href or "/changelog/bionic-v"+version
    title=title or "Bionic "+version
    blocks=blocks if blocks is not None else f"<ul><li>{notes}</li></ul>"
    return f'<article><a href="{href}"><span>{title}</span></a><div><div><h2>{title}</h2><div><div class="markdown-body">{blocks}</div></div></div><div>{day}</div></div></article>'


class BionicChangelog(unittest.TestCase):
    def source(self):
        return next(s for s in load_sources(Path(__file__).resolve().parents[1]/"config/sources.json") if s["url"]==BIONIC_LISTING)

    def test_exact_stable_product_date_and_version_not_build(self):
        rows,rejected=parse_bionic_changelog(page(bionic_card()),FIXED_TODAY)
        self.assertEqual(rejected,0);self.assertEqual(len(rows),1)
        row=rows[0]
        self.assertEqual(row["link"],"https://lmstudio.ai/changelog/bionic-v1.2.9")
        self.assertEqual(row["title"],"Bionic 1.2.9")
        self.assertEqual(row["published"],"2026-11-04");self.assertEqual(row["published_at"],"")
        self.assertNotIn("build",row);self.assertIn("2026-11-04",row["summary"])
        self.assertIn("Synthetic agent fix",row["summary"])
        self.assertEqual(parse_changelog(page(bionic_card()),FIXED_TODAY),([],1))
        self.assertEqual(parse_bionic_changelog(page(lm_card()),FIXED_TODAY),([],1))

    def test_reject_cross_product_preview_future_duplicate_and_malformed_cards(self):
        bad=[bionic_card(version="1.2.9-beta"),bionic_card(href="https://other.test/changelog/bionic-v1.2.9"),
             bionic_card(href="/changelog/bionic-v1.2.9?preview=1"),bionic_card(title="LM Studio 1.2.9"),
             bionic_card(day="Nov 5, 2026"),bionic_card(day="Nov 31, 2026"),
             bionic_card(blocks="<p><strong>Build 1</strong></p><ul><li>Wrong</li></ul>"),
             bionic_card(notes="<script>wrong</script>"),bionic_card(notes="<article>Nested</article>"),
             bionic_card(blocks="<ul></ul>")]
        for value in bad:
            with self.subTest(value=value):
                rows,rejected=parse_bionic_changelog(page(value),FIXED_TODAY)
                self.assertEqual(rows,[]);self.assertGreaterEqual(rejected,1)
        self.assertEqual(parse_bionic_changelog(page(bionic_card(),bionic_card(day="bad")),FIXED_TODAY),([],2))
        self.assertEqual(parse_changelog(page(lm_card(),lm_card(day="bad")),FIXED_TODAY),([],2))
        rows,reject=parse_bionic_changelog(page(lm_card(),bionic_card()),FIXED_TODAY)
        self.assertEqual(len(rows),1);self.assertEqual(reject,1)

    def test_config_exact_kind_and_scope(self):
        import tempfile,json
        source=self.source()
        self.assertEqual(source["kind"],"bionic_changelog")
        self.assertTrue(source["wire_only"]);self.assertFalse(source["read_articles"])
        self.assertEqual(source["max_items"],3);self.assertEqual(source["cadence_hours"],24)
        for patch in [{"url":"https://lmstudio.ai/changelog/lmstudio"},{"name":"LM Studio Stable Changelog"},{"wire_only":False},{"read_articles":True},{"max_items":4},{"cadence_hours":1}]:
            with self.subTest(patch=patch),tempfile.TemporaryDirectory() as d:
                p=Path(d)/"sources.json";p.write_text(json.dumps({"sources":[{**source,**patch}]}))
                with self.assertRaises(ConfigError):load_sources(p)

    def test_replay_version_correction_preserves_first_day_and_no_duplicate(self):
        store=temp_store(self);source=self.source()
        class Replay:
            def __init__(self):self.calls=[];self.body=page(bionic_card(),bionic_card("1.2.8","Nov 3, 2026"),bionic_card("1.2.7","Nov 2, 2026"),bionic_card("1.2.6","Nov 1, 2026"));self.final=BIONIC_LISTING;self.unchanged=False
            def get(self,url,**kw):
                self.calls.append((url,kw));assert url==BIONIC_LISTING
                return FetchResult(url,self.final,304 if self.unchanged else 200,self.body,etag='"one"',not_modified=self.unchanged)
        f=Replay()
        def run(day):
            return run_scan(store,[source],fetcher=f,now=FIXED_NOW+timedelta(days=day),today=FIXED_TODAY+timedelta(days=day))
        a=run(0);self.assertEqual((a["headlines"],a["findings"],a["watchlist"]),(3,0,0))
        self.assertEqual(run(1)["headlines"],0)
        url="https://lmstudio.ai/changelog/bionic-v1.2.9"
        def saved():
            with store.reader() as c:return dict(c.execute("SELECT * FROM headlines WHERE url=?",(url,)).fetchone())
        original=saved()
        f.body=page(bionic_card(day="Nov 3, 2026",notes="Corrected note"),bionic_card("1.3.0","Nov 6, 2026"))
        self.assertEqual(run(2)["headlines"],1)
        row=saved()
        for key in ["date","run_id","captured_at"]:self.assertEqual(row[key],original[key])
        self.assertIn("2026-11-03",row["signal"]);self.assertIn("First recorded",row["signal"])
        self.assertNotIn("Build",row["headline"]);self.assertIn("Corrected note",row["summary"])
        f.unchanged=True;self.assertEqual(run(3)["sources"][0]["status"],"not_modified")
        self.assertEqual(f.calls[-1][1]["etag"],'"one"')
        with store.transaction() as c:c.execute("DELETE FROM headlines WHERE url=?",(url,))
        f.unchanged=False;f.body=page(bionic_card(notes="Another corrected note"))
        self.assertEqual(run(4)["headlines"],0)
        with store.reader() as c:self.assertIsNone(c.execute("SELECT * FROM headlines WHERE url=?",(url,)).fetchone())
        self.assertEqual(len(f.calls),5)

    def test_partial_cards_and_wrong_listing_redirect(self):
        store=temp_store(self);source=self.source()
        class Replay:
            def __init__(self):self.final=BIONIC_LISTING
            def get(self,url,**kw):return FetchResult(url,self.final,200,page(bionic_card(),bionic_card("1.2.8","bad")),etag='"one"')
        f=Replay()
        a=run_scan(store,[source],fetcher=f,now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(a["headlines"],1);self.assertIn("Bionic",a["sources"][0]["detail"])
        self.assertFalse(store.source_state(BIONIC_LISTING).get("etag"))
        f.final="https://lmstudio.ai/changelog/lmstudio"
        b=run_scan(store,[source],fetcher=f,now=FIXED_NOW+timedelta(days=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual(b["sources"][0]["status"],"error")
