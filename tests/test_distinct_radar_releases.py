"""Similar titles must not collapse distinct same-publisher or versioned releases."""
import unittest
from datetime import timedelta

from franky.scanner import _cluster, run_scan
from franky.scoring import similarity
from .helpers import FEED_HEADERS, FIXED_NOW, FIXED_TODAY, LONG_TEXT, FakeSite, quick_fetcher, rss, source_for, temp_store


def entry(source, url, title, score=4.0):
    return {"source":{"name":source,"url":"https://%s.test/feed" % source},
            "item":{"url":url,"title":title},"assessment":{"score":score},"also":[]}


class DistinctRadarReleases(unittest.TestCase):
    def test_same_publisher_distinct_urls_do_not_merge_by_title(self):
        a=entry("one","https://one.test/releases/1","Tool releases v1.0.0 for local AI agents")
        b=entry("one","https://one.test/releases/2","Tool releases v1.1.0 for local AI agents")
        self.assertGreaterEqual(similarity(a["item"]["title"],b["item"]["title"]),0.55)
        kept,merged=_cluster([a,b])
        self.assertEqual(len(kept),2)
        self.assertEqual(merged,[])

    def test_conflicting_explicit_versions_across_publisher_titles_remain_separate(self):
        a=entry("one","https://one.test/release","Tool releases v1.0.0 for local AI agents")
        b=entry("two","https://two.test/release","Tool releases version 1.1.0 for local AI agents")
        self.assertGreaterEqual(similarity(a["item"]["title"],b["item"]["title"]),0.55)
        self.assertEqual(len(_cluster([a,b])[0]),2)
        # A bare three-component release number is also specific evidence.
        a["item"]["title"]="Tool releases 0.12.1 for local AI agents"
        b["item"]["title"]="Tool releases 0.12.2 for local AI agents"
        self.assertEqual(len(_cluster([a,b])[0]),2)

    def test_same_version_cross_source_reporting_and_exact_url_still_merge(self):
        a=entry("one","https://one.test/release","Tool releases v1.0.0 for local AI agents",4.5)
        b=entry("two","https://two.test/release","Tool releases version 1.0.0 for local AI agents",4.0)
        kept,merged=_cluster([b,a])
        self.assertEqual((kept,merged),([a],[b]))
        self.assertEqual(a["also"],["two"])
        b["item"]["url"]=a["item"]["url"]
        b["item"]["title"]="Tool releases v2.0.0 for local AI agents"
        kept,merged=_cluster([a,b])
        self.assertEqual((kept,merged),([a],[b]))

    def test_release_version_tokens_are_conservative(self):
        from franky.scanner import release_versions
        self.assertEqual(release_versions("Tool version 1.2 and v2.0.0-rc1."),{"1.2","2.0.0-rc1"})
        self.assertEqual(release_versions("Tool releases 0.12.1"),{"0.12.1"})
        self.assertEqual(release_versions("Price $0.50; speed 1.2 seconds; endpoint 127.0.0.1"),set())

    def test_same_feed_distinct_release_records_are_kept_and_replay_adds_nothing(self):
        store=temp_store(self)
        site=FakeSite({"/robots.txt":(200,"User-agent: *\nAllow: /\n",{"Content-Type":"text/plain"})})
        self.addCleanup(site.close)
        entries=[("Tool releases v1.0.0 for local AI agents",site.base+"/release1","Tue, 03 Nov 2026 10:00:00 GMT",LONG_TEXT),
                 ("Tool releases v1.1.0 for local AI agents",site.base+"/release2","Tue, 03 Nov 2026 11:00:00 GMT",LONG_TEXT)]
        site.routes["/feed"]=(200,rss(*entries),FEED_HEADERS)
        source=source_for(site.base+"/feed")
        result=run_scan(store,[source],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(result["headlines"],2)
        with store.reader() as conn:
            outcomes={r["url"]:r["outcome"] for r in conn.execute("SELECT url,outcome FROM seen_items")}
            self.assertEqual(outcomes,{site.base+"/release1":"stored",site.base+"/release2":"stored"})
        again=run_scan(store,[source],fetcher=quick_fetcher(),now=FIXED_NOW+timedelta(minutes=5),today=FIXED_TODAY,force=True)
        self.assertEqual((again["headlines"],again["findings"],again["updated"]),(0,0,0))
