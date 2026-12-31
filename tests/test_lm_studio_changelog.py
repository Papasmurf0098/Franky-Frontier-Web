"""Native build listings: exact source, dates, versions and one request per check."""
import json
import unittest
import tempfile
from datetime import timedelta
from pathlib import Path
from franky.fetcher import FetchResult
from franky.lm_studio_changelog import LISTING, parse_changelog
from franky.parsing import FeedError
from franky.scanner import load_sources, run_scan, ConfigError
from .helpers import FIXED_NOW, FIXED_TODAY, temp_store


def card(version="0.4.32", build=3, day="Nov 4, 2026", href=None, title=None, notes="A synthetic fix.", older=""):
    href=href or "/changelog/lmstudio/lmstudio-v"+version
    title=title or "LM Studio "+version
    return f'<article><a href="{href}"><span>{title}</span></a><div><div><h2>{title}</h2><div><div class="markdown-body"><p><strong>Build {build}</strong></p><ul><li>{notes}</li></ul>{older}</div></div></div><div>{day}</div></div></article>'


def page(*cards):
    return '<html><body><main>'+''.join(cards)+'</main></body></html>'


class LMStudioChangelog(unittest.TestCase):
    def source(self):
        return next(s for s in load_sources(Path(__file__).resolve().parents[1]/"config/sources.json") if s["url"]==LISTING)

    def test_native_card_requires_exact_version_build_and_calendar_day(self):
        rows,rejected=parse_changelog(page(card(older='<p><strong>Build 2</strong></p><ul><li>Older note.</li></ul>')),FIXED_TODAY)
        self.assertEqual(rejected,0)
        self.assertEqual(len(rows),1)
        row=rows[0]
        self.assertEqual(row["link"],"https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.4.32")
        self.assertEqual(row["title"],"LM Studio 0.4.32 (Build 3)")
        self.assertEqual(row["published"],"2026-11-04")
        self.assertEqual(row["published_at"],"")
        self.assertIn("2026-11-04",row["summary"])
        self.assertIn("synthetic fix",row["summary"])
        self.assertNotIn("Older note",row["summary"])

    def test_invalid_and_ambiguous_cards_do_not_supply_dates_or_urls(self):
        bad=[
          card(href="https://other.test/changelog/lmstudio/lmstudio-v0.4.32"),
          card(href="https://lmstudio.ai.evil.test/changelog/lmstudio/lmstudio-v0.4.32"),
          card(href="/changelog/lmstudio/lmstudio-v0.4.32?preview=1"),
          card(version="0.4.32-beta"),
          card(title="Bionic 0.4.32"),
          card(day="Nov 31, 2026"), card(day="Nov 5, 2026"),
          card(day=""), card(day="Nov 4, 2026 Nov 3, 2026"),
          card(older="<p><strong>Build 4</strong></p>"),
          card(notes="<script>wrong</script>"),
          card(notes="<article><p>nested</p></article>"),
          card(build=0),
        ]
        for value in bad:
            with self.subTest(value=value):
                rows,count=parse_changelog(page(value),FIXED_TODAY)
                self.assertEqual(rows,[])
                self.assertGreaterEqual(count,1)
        rows,reject=parse_changelog(page(card(),card(build=2)),FIXED_TODAY)
        self.assertEqual(rows,[]);self.assertEqual(reject,2)
        rows,reject=parse_changelog(page('<template>'+card()+'</template>',card(version="0.4.31")),FIXED_TODAY)
        self.assertEqual(len(rows),1);self.assertIn("0.4.31",rows[0]["title"])

    def test_bounded_response_and_cards_fail_closed(self):
        with self.assertRaises(FeedError):
            parse_changelog(page(*[card(f"0.4.{i}") for i in range(25)]),FIXED_TODAY)
        with self.assertRaises(FeedError):
            parse_changelog(" "*5_000_001,FIXED_TODAY)
        rows,reject=parse_changelog(page(card(notes="x"*49000),card("0.4.31")),FIXED_TODAY)
        self.assertEqual((len(rows),reject),(1,1))

    def test_bounded_source_is_exact_and_wire_only(self):
        s=self.source()
        self.assertEqual(s["kind"],"lm_studio_changelog")
        self.assertTrue(s["wire_only"])
        self.assertEqual(s["max_items"],3)
        self.assertGreaterEqual(s["cadence_hours"],24)
        self.assertFalse(s.get("read_articles",False))
        for patch in [{"url":"https://lmstudio.ai/changelog"},{"name":"Other"},{"wire_only":False},
                      {"read_articles":True},{"max_items":4},{"cadence_hours":1}]:
            with self.subTest(patch=patch), tempfile.TemporaryDirectory() as directory:
                path=Path(directory)/"sources.json"
                path.write_text(json.dumps({"sources":[{**s,**patch}]}))
                with self.assertRaises(ConfigError):load_sources(path)

    def test_replay_build_update_is_not_new_version_and_lower_build_cannot_regress(self):
        s=self.source();store=temp_store(self)
        class Replay:
            def __init__(self):self.calls=[];self.body=page(card(),card("0.4.31",1,"Nov 3, 2026"),card("0.4.30",2,"Nov 2, 2026"),card("0.4.29",1,"Nov 1, 2026"));self.not_modified=False
            def get(self,url,**kw):
                self.calls.append((url,kw))
                if url!=LISTING:raise AssertionError("No article request allowed")
                return FetchResult(url,url,304 if self.not_modified else 200,self.body,etag='"v1"',not_modified=self.not_modified)
        f=Replay()
        def run(day):
            return run_scan(store,[s],fetcher=f,now=FIXED_NOW+timedelta(days=day),today=FIXED_TODAY+timedelta(days=day))
        a=run(0);self.assertEqual((a["headlines"],a["findings"],a["watchlist"]),(3,0,0))
        self.assertEqual(run(1)["headlines"],0)
        f.body=page(card(build=4,day="Nov 6, 2026"),card("0.4.31",1,"Nov 3, 2026"))
        self.assertEqual(run(2)["headlines"],0)
        def saved():
            with store.reader() as c:
                return dict(c.execute("SELECT * FROM headlines WHERE url LIKE '%0.4.32'").fetchone())
        row=saved()
        self.assertIn("Build 4",row["headline"]);self.assertEqual(row["date"],"2026-11-04")
        self.assertIn("2026-11-06",row["signal"])
        self.assertIn("First",row["signal"])
        f.body=page(card(build=2,day="Nov 3, 2026"));self.assertEqual(run(3)["headlines"],0)
        self.assertEqual(saved(),row)
        f.not_modified=True
        self.assertEqual(run(4)["sources"][0]["status"],"not_modified")
        self.assertEqual(len(f.calls),5)
        # A version whose original Wire row expired is not a new version.
        with store.transaction() as c:
            c.execute("DELETE FROM headlines WHERE url LIKE '%0.4.32'")
        f.not_modified=False;f.body=page(card(build=5,day="Nov 9, 2026"))
        self.assertEqual(run(5)["headlines"],0)
        with store.reader() as c:
            self.assertIsNone(c.execute("SELECT * FROM headlines WHERE url LIKE '%0.4.32'").fetchone())
        self.assertEqual(f.calls[-1][1]["etag"],'"v1"')

    def test_partial_and_wrong_redirect_do_not_claim_full_read(self):
        store=temp_store(self);s=self.source()
        class Replay:
            def __init__(self):self.final=LISTING
            def get(self,url,**kw):return FetchResult(url,self.final,200,page(card(),card("0.4.31",day="unknown")),etag='"v1"')
        f=Replay()
        a=run_scan(store,[s],fetcher=f,now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(a["headlines"],1)
        self.assertIn("changelog",a["sources"][0]["detail"].lower())
        self.assertFalse(store.source_state(LISTING).get("etag"))
        f.final="https://lmstudio.ai/changelog"
        b=run_scan(store,[s],fetcher=f,now=FIXED_NOW+timedelta(days=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual(b["sources"][0]["status"],"error")
