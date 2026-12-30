"""Old Radar candidates retain stale outcomes without unnecessary scoring."""
from contextlib import contextmanager
import unittest
from datetime import timedelta
from unittest.mock import patch

from franky.scanner import run_scan
from franky.scoring import assess
from .helpers import FEED_HEADERS, FIXED_NOW, FIXED_TODAY, FakeSite, LONG_TEXT, quick_fetcher, rss, source_for, temp_store


class StaleRadarGate(unittest.TestCase):
    def setUp(self):
        self.store=temp_store(self)
        self.site=FakeSite({"/robots.txt":(200,"User-agent: *\nAllow: /\n",{"Content-Type":"text/plain"})})
        self.addCleanup(self.site.close)
        self.radar=source_for(self.site.base+"/radar",name="Radar source")
        self.wire=source_for(self.site.base+"/wire",wire_only=True,name="Wire source")
        self.old=("Old agent app",self.site.base+"/old","Mon, 03 Aug 2026 10:00:00 GMT",LONG_TEXT)
        self.fresh=("New agent app",self.site.base+"/fresh","Tue, 03 Nov 2026 10:00:00 GMT",LONG_TEXT)
        self.site.routes["/wire"]=(200,rss(("Wire headline",self.site.base+"/wire-news","Tue, 03 Nov 2026 10:00:00 GMT","Brief")),FEED_HEADERS)
        self.queries=[]
        reader=self.store.reader
        @contextmanager
        def traced_reader():
            with reader() as conn:
                conn.set_trace_callback(self.queries.append)
                yield conn
        self.reader=traced_reader

    def scan(self,*rows):
        self.site.routes["/radar"]=(200,rss(*rows),FEED_HEADERS)
        with patch.object(self.store,"reader",self.reader), patch("franky.scanner.assess",wraps=assess) as scorer:
            result=run_scan(self.store,[self.wire,self.radar],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
            return result, scorer.call_count

    def test_old_radar_does_not_score_and_fresh_radar_is_unchanged(self):
        result,calls=self.scan(self.old,self.fresh)
        self.assertEqual(calls,1)
        self.assertEqual((result["headlines"],result["stale"],result["findings"]),(2,1,1))
        with self.store.reader() as conn:
            outcomes={row["url"]:row["outcome"] for row in conn.execute("SELECT url,outcome FROM seen_items")}
        self.assertEqual(outcomes[self.site.base+"/old"],"stale")
        self.assertEqual(outcomes[self.site.base+"/fresh"],"stored")
        self.assertEqual(outcomes[self.site.base+"/wire-news"],"wire")
        self.assertEqual(sum("SELECT source_url, headline FROM findings" in sql for sql in self.queries),1)
        data=self.store.dashboard_data()
        self.assertEqual(data["findings"][0]["headline"],"New agent app")

    def test_only_stale_radar_does_not_load_history_ledger(self):
        result,calls=self.scan(self.old)
        self.assertEqual(calls,0)
        self.assertEqual((result["headlines"],result["stale"],result["findings"]),(1,1,0))
        self.assertFalse(any("SELECT source_url, headline FROM findings" in sql for sql in self.queries))
        with patch("franky.scanner.assess",wraps=assess) as scorer:
            again=run_scan(self.store,[self.wire,self.radar],fetcher=quick_fetcher(),now=FIXED_NOW+timedelta(minutes=5),today=FIXED_TODAY,force=True)
            self.assertEqual(scorer.call_count,0)
        self.assertEqual((again["headlines"],again["stale"],again["findings"]),(0,0,0))
