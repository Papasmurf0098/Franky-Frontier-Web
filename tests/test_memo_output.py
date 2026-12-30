"""Scan/memo output must distinguish new Wire, Radar and Watchlist records."""
import unittest
from datetime import timedelta
from franky.report import memo_takeaway,render_report
from franky.scanner import run_scan
from .helpers import FIXED_NOW,FIXED_TODAY,FakeSite,FEED_HEADERS,rss,source_for,temp_store,quick_fetcher

class MemoOutput(unittest.TestCase):
    def test_scoped_fallback_preserves_highlight_and_distinguishes_output(self):
        self.assertEqual(memo_takeaway([{"headline":"A lead","source_name":"P"}],7,1,True),"A lead (P)")
        self.assertEqual(memo_takeaway([],7,1),"No new or updated Radar findings recorded. 7 new Wire headlines; 1 new Watchlist item.")
        self.assertEqual(memo_takeaway([],0,0,True),"No new or updated Radar findings recorded. 0 new Wire headlines; 0 new Watchlist items. Coverage incomplete.")
        self.assertNotIn("Nothing new",memo_takeaway([],127,2))

    def test_wire_only_real_scan_and_repeat_record_scoped_takeaway(self):
        store=temp_store(self)
        site=FakeSite({"/robots.txt":"User-agent: *\nAllow: /\n"});self.addCleanup(site.close)
        site.routes["/feed"]=(200,rss(("A wire story",site.base+"/a","Tue, 03 Nov 2026 10:00:00 GMT","A summary")),FEED_HEADERS)
        s=source_for(site.base+"/feed",wire_only=True)
        result=run_scan(store,[s],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((result["headlines"],result["findings"],result["watchlist"]),(1,0,0))
        self.assertIn("1 new Wire headline",result["top_takeaway"])
        self.assertIn("0 new Radar findings",result["summary"])
        self.assertIn("1 new on the news wire",result["summary"])
        with store.reader() as conn:
            run=conn.execute("SELECT top_takeaway FROM runs WHERE run_id=?",(result["run_id"],)).fetchone()
        self.assertEqual(run["top_takeaway"],result["top_takeaway"])
        repeat=run_scan(store,[s],fetcher=quick_fetcher(),force=True,now=FIXED_NOW+timedelta(minutes=5),today=FIXED_TODAY)
        self.assertIn("0 new Wire headlines",repeat["top_takeaway"])
        self.assertIn("0 new on the news wire",repeat["summary"])

    def test_wire_and_failed_source_report_incomplete_coverage(self):
        store=temp_store(self);site=FakeSite({"/robots.txt":"User-agent: *\nAllow: /\n"});self.addCleanup(site.close)
        site.routes["/feed"]=(200,rss(("Wire news",site.base+"/a","Tue, 03 Nov 2026 10:00:00 GMT","Summary")),FEED_HEADERS)
        site.routes["/broken"]=(503,"Unavailable")
        a=source_for(site.base+"/feed",wire_only=True);b=source_for(site.base+"/broken",wire_only=True,name="Failed source")
        result=run_scan(store,[a,b],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(result["headlines"],1)
        self.assertIn("1 new Wire headline",result["top_takeaway"])
        self.assertIn("Coverage incomplete",result["top_takeaway"])

    def test_report_no_radar_does_not_contradict_wire_or_watch_output(self):
        run={"run_id":"FF-test","time_range":"2026-11-01 to 2026-11-03","summary":"49 new on the news wire. 1 new Watchlist item."}
        report=render_report(run,[],[{"item_trend":"A watch lead","what_needs_confirmation":"Check access"}],[])
        self.assertIn("49 new on the news wire",report)
        self.assertIn("No new or updated Radar findings recorded",report)
        self.assertIn("A watch lead: Check access",report)
        self.assertNotIn("Nothing new.",report)

    def test_partial_article_coverage_is_disclosed_even_if_source_status_ok(self):
        store=temp_store(self)
        site=FakeSite({"/robots.txt":"User-agent: *\nAllow: /\n"});self.addCleanup(site.close)
        site.routes["/feed"]=(200,rss(("Build an agent app",site.base+"/article","Tue, 03 Nov 2026 10:00:00 GMT","")),FEED_HEADERS)
        site.routes["/article"]=(503,"busy")
        source=source_for(site.base+"/feed",read_articles=True)
        result=run_scan(store,[source],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(result["sources"][0]["status"],"ok")
        self.assertIn("1 source with incomplete article coverage",result["summary"])
        self.assertIn("Coverage incomplete",result["top_takeaway"])
