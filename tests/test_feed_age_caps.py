"""Explicitly old feed rows cannot exhaust eligible unknown-date coverage."""
import unittest
from datetime import timedelta

from franky.scanner import run_scan
from .helpers import FIXED_NOW,FIXED_TODAY,FakeSite,quick_fetcher,source_for,temp_store,rss,FEED_HEADERS,LONG_TEXT
from .test_api_sources import ROBOTS_OK


class FeedAgeCaps(unittest.TestCase):
    def setUp(self):
        self.store=temp_store(self)
        self.site=FakeSite(dict(ROBOTS_OK)); self.addCleanup(self.site.close)

    def scan(self,source,now=FIXED_NOW):
        return run_scan(self.store,[source],fetcher=quick_fetcher(),now=now,today=FIXED_TODAY,force=True)

    def test_explicit_old_rows_do_not_displace_undated_wire_candidates(self):
        source=source_for(self.site.base+"/feed",wire_only=True,max_items=2)
        old="Mon, 03 Aug 2026 10:00:00 GMT"
        rows=[
            ("Old one",self.site.base+"/old1",old,"Brief"),
            ("Old two",self.site.base+"/old2",old,"Brief"),
            ("Unknown one",self.site.base+"/unknown1","","Brief"),
            ("Unknown two",self.site.base+"/unknown2","","Brief"),
            ("Outside eligible cap",self.site.base+"/unknown3","","Brief"),
        ]
        self.site.routes["/feed"]=(200,rss(*rows),FEED_HEADERS)
        result=self.scan(source)
        self.assertEqual((result["headlines"],result["stale"]),(2,2))
        self.assertEqual({h["url"] for h in self.store.dashboard_data()["headlines"]},{self.site.base+"/unknown1",self.site.base+"/unknown2"})
        self.assertIsNone(self.store.seen_item(self.site.base+"/unknown3"))
        self.assertEqual(self.store.seen_item(self.site.base+"/old1")["outcome"],"stale")
        replay=self.scan(source,FIXED_NOW+timedelta(minutes=5))
        self.assertEqual((replay["headlines"],replay["stale"]),(0,0))
        self.assertEqual(sum(self.site.hits(path) for path in ("/unknown1","/unknown2","/old1","/old2")),0)

    def test_explicit_old_short_article_never_fetched_but_unknown_article_is_read(self):
        source=source_for(self.site.base+"/feed",max_items=1)
        self.site.routes["/feed"]=(200,rss(
            ("Old local agent app",self.site.base+"/old","Mon, 03 Aug 2026 10:00:00 GMT",""),
            ("New local agent app",self.site.base+"/fresh","","")
        ),FEED_HEADERS)
        self.site.routes["/old"]=(503,"not needed",{})
        self.site.routes["/fresh"]=(200,"<html><title>New local agent app</title><article><p>"+LONG_TEXT+"</p></article></html>",{"Content-Type":"text/html"})
        result=self.scan(source)
        self.assertEqual((result["headlines"],result["stale"],result["findings"]),(1,1,1))
        self.assertEqual(self.site.hits("/old"),0)
        self.assertEqual(self.site.hits("/fresh"),1)
        self.assertEqual(result["sources"][0]["status"],"ok")
