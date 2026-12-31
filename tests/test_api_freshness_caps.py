"""Old ranked API entries cannot spend the bounded fresh-candidate capacity."""
import json
import unittest
from datetime import timedelta

from franky.scanner import run_scan
from .helpers import FIXED_NOW, FIXED_TODAY, FakeSite, quick_fetcher, source_for, temp_store


class APIFreshnessCaps(unittest.TestCase):
    def test_stale_ranked_api_entries_are_remembered_but_do_not_displace_fresh_slots(self):
        store=temp_store(self)
        site=FakeSite({"/robots.txt":(200,"User-agent: *\nAllow: /\n",{"Content-Type":"text/plain"})})
        self.addCleanup(site.close)
        def hit(i,days):
            date=(FIXED_TODAY-timedelta(days=days)).isoformat()+"T10:00:00Z" if days is not None else ""
            return {"objectID":str(i),"title":"Synthetic news story %d" % i,"url":"https://example.test/item/%d" % i,
                    "created_at":date,"points":200-i}
        hits=[hit(1,150),hit(2,61),hit(3,60),hit(4,1),hit(5,0)]
        site.routes["/api"]=(200,json.dumps({"hits":hits}),{"Content-Type":"application/json"})
        source=source_for(site.base+"/api",kind="api",adapter="hacker_news",wire_only=True,max_items=2)
        result=run_scan(store,[source],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((result["headlines"],result["stale"]),(2,2))
        self.assertIn("2 old-dated API candidates did not use eligible slots",result["sources"][0]["detail"])
        with store.reader() as conn:
            self.assertEqual({r["url"] for r in conn.execute("SELECT url FROM headlines")},
                             {"https://example.test/item/3","https://example.test/item/4"})
            self.assertEqual({r["url"]:r["outcome"] for r in conn.execute("SELECT url,outcome FROM seen_items")},
                             {"https://example.test/item/1":"stale","https://example.test/item/2":"stale",
                              "https://example.test/item/3":"wire","https://example.test/item/4":"wire"})
        # A replay keeps the same eligible ranked slice rather than leaking item 5.
        replay=run_scan(store,[source],fetcher=quick_fetcher(),force=True,
                        now=FIXED_NOW+timedelta(minutes=5),today=FIXED_TODAY)
        self.assertEqual((replay["headlines"],replay["stale"]),(0,0))
        self.assertIsNone(store.seen_item("https://example.test/item/5"))

    def test_unknown_date_remains_eligible_and_provider_rank_is_preserved(self):
        store=temp_store(self)
        site=FakeSite({"/robots.txt":(200,"User-agent: *\nAllow: /\n",{"Content-Type":"text/plain"})})
        self.addCleanup(site.close)
        hits=[{"objectID":"1","title":"Old","url":"https://example.test/old","created_at":"2026-01-01T00:00:00Z"},
              {"objectID":"2","title":"Unknown","url":"https://example.test/unknown"},
              {"objectID":"3","title":"Newer","url":"https://example.test/new","created_at":"2026-11-03T10:00:00Z"}]
        site.routes["/api"]=(200,json.dumps({"hits":hits}),{"Content-Type":"application/json"})
        source=source_for(site.base+"/api",kind="api",adapter="hacker_news",wire_only=True,max_items=1)
        result=run_scan(store,[source],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((result["headlines"],result["stale"]),(1,1))
        with store.reader() as conn:
            row=conn.execute("SELECT url,date,published_at FROM headlines").fetchone()
            self.assertEqual(tuple(row),("https://example.test/unknown","",""))
