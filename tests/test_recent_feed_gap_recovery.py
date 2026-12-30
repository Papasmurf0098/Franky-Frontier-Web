"""A quiet opted-in feed may fill a small recent unseen gap without forcing a scan."""
import json
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from franky.fetcher import FetchResult
from franky.scanner import ConfigError,load_sources,run_scan
from .helpers import FIXED_NOW,FIXED_TODAY,temp_store,rss

ROOT=Path(__file__).resolve().parents[1]
BASE="https://openai.com/index/"
SOURCE=next(s for s in load_sources(ROOT/"config"/"sources.json") if s["name"]=="OpenAI News")
DESC="Publisher reports a new product. " * 10
WHEN="Tue, 03 Nov 2026 10:00:00 GMT"
RECENT="Mon, 02 Nov 2026 10:00:00 GMT"
OLD="Wed, 30 Sep 2026 10:00:00 GMT"

def row(slug,when=WHEN):
    return ("Distinct "+slug,BASE+slug,when,DESC)

class Replay:
    def __init__(self,rows):
        self.rows=rows;self.calls=[];self.unchanged=False
    def get(self,url,**kw):
        self.calls.append((url,kw))
        if url!=SOURCE["url"]:raise AssertionError("Unexpected article request")
        return FetchResult(url,url,304 if self.unchanged else 200,"" if self.unchanged else rss(*self.rows),
                           etag='"fixture"',not_modified=self.unchanged)

class RecentGapRecovery(unittest.TestCase):
    def source(self,**changes):
        return dict(SOURCE,max_items=2,read_articles=False,**changes)
    def run_at(self,store,source,fetch,n):
        when=FIXED_NOW+timedelta(days=n,minutes=n)
        return run_scan(store,[source],fetcher=fetch,now=when,today=when.date())

    def test_only_opted_in_quiet_recent_unseen_candidates_two_at_most(self):
        self.assertIs(SOURCE.get("recover_recent_feed_gaps"),True)
        store=temp_store(self)
        feed=Replay([row("top-one"),row("top-two"),row("gap-one",RECENT),row("gap-two",RECENT),
                    row("gap-three",RECENT),row("old-gap",OLD),row("unknown-gap","")])
        first=self.run_at(store,self.source(),feed,0)
        self.assertEqual(first["headlines"],2)
        second=self.run_at(store,self.source(),feed,1)
        self.assertEqual(second["headlines"],2)
        self.assertIn("2 recent unseen",second["sources"][0]["detail"])
        third=self.run_at(store,self.source(),feed,2)
        self.assertEqual(third["headlines"],1)
        fourth=self.run_at(store,self.source(),feed,3)
        self.assertEqual(fourth["headlines"],0)
        with store.reader() as conn:
            urls={r[0] for r in conn.execute("SELECT url FROM headlines")}
        self.assertEqual(urls,{BASE+x for x in ("top-one","top-two","gap-one","gap-two","gap-three")})
        self.assertEqual(len(feed.calls),4)
        self.assertEqual(feed.calls[1][1]["etag"],'"fixture"')

    def test_busy_top_and_304_are_not_bypassed(self):
        store=temp_store(self);feed=Replay([row("top-one"),row("top-two"),row("gap",RECENT)])
        self.assertEqual(self.run_at(store,self.source(),feed,0)["headlines"],2)
        feed.rows=[row("new-top","Wed, 04 Nov 2026 12:00:00 GMT"),row("top-one"),row("top-two"),row("gap",RECENT)]
        self.assertEqual(self.run_at(store,self.source(),feed,1)["headlines"],1)
        with store.reader() as conn:
            self.assertIsNone(conn.execute("SELECT url FROM headlines WHERE url=?",(BASE+"gap",)).fetchone())
        feed.unchanged=True
        self.assertEqual(self.run_at(store,self.source(),feed,2)["headlines"],0)
        self.assertEqual(len(feed.calls),3)
        self.assertEqual(feed.calls[-1][1]["etag"],'"fixture"')

    def test_disabled_recovery_and_invalid_configuration(self):
        store=temp_store(self);feed=Replay([row("top-one"),row("top-two"),row("gap",RECENT)])
        source=dict(self.source(),recover_recent_feed_gaps=False)
        self.assertEqual(self.run_at(store,source,feed,0)["headlines"],2)
        self.assertEqual(self.run_at(store,source,feed,1)["headlines"],0)
        for change in ({"recover_recent_feed_gaps":1},{"recover_recent_feed_gaps":"true"},{"kind":"page","article_path":"/index/","recover_recent_feed_gaps":True}):
            with self.subTest(change=change),TemporaryDirectory() as tmp:
                path=Path(tmp)/"sources.json";path.write_text(json.dumps({"sources":[dict(SOURCE,**change)]}))
                with self.assertRaises(ConfigError):load_sources(path)
