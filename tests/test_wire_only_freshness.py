"""Wire-only ingestion shares the freshness gate without doing unused Radar scoring."""
import unittest
from datetime import timedelta
from unittest.mock import patch

from franky.scanner import run_scan
from franky.scoring import assess
from .helpers import FEED_HEADERS, FIXED_NOW, FIXED_TODAY, FakeSite, LONG_TEXT, quick_fetcher, rss, source_for, temp_store


class WireOnlyFreshness(unittest.TestCase):
    def test_wire_only_uses_age_gate_but_never_scores_or_compares_headlines(self):
        store=temp_store(self)
        site=FakeSite({"/robots.txt":(200,"User-agent: *\nAllow: /\n",{"Content-Type":"text/plain"})})
        self.addCleanup(site.close)
        fresh=("Fresh",site.base+"/fresh","Tue, 03 Nov 2026 10:00:00 GMT","Brief")
        old=("Old",site.base+"/old","Mon, 03 Aug 2026 10:00:00 GMT","Brief")
        unknown=("Unknown date",site.base+"/unknown","","Brief")
        site.routes["/wire"]=(200,rss(fresh,old,unknown),FEED_HEADERS)
        site.routes["/radar"]=(200,rss(("New agent app",site.base+"/agent","Tue, 03 Nov 2026 10:00:00 GMT",LONG_TEXT)),FEED_HEADERS)
        wire=source_for(site.base+"/wire",wire_only=True,name="Wire source")
        radar=source_for(site.base+"/radar",name="Radar source")
        with patch("franky.scanner.assess", wraps=assess) as scorer:
            result=run_scan(store,[wire,radar],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
            self.assertEqual(scorer.call_count,1)
            self.assertEqual(scorer.call_args.args[1]["name"],"Radar source")
        self.assertEqual((result["headlines"],result["stale"],result["findings"]),(3,1,1))
        with store.reader() as conn:
            outcomes={row["url"]:row["outcome"] for row in conn.execute("SELECT url,outcome FROM seen_items")}
            self.assertEqual(outcomes[site.base+"/fresh"],"wire")
            self.assertEqual(outcomes[site.base+"/old"],"stale")
            self.assertEqual(outcomes[site.base+"/unknown"],"wire")
            self.assertEqual(outcomes[site.base+"/agent"],"stored")
        self.assertEqual(site.hits("/fresh")+site.hits("/unknown")+site.hits("/old"),0)
        with patch("franky.scanner.assess", wraps=assess) as scorer:
            again=run_scan(store,[wire,radar],fetcher=quick_fetcher(),now=FIXED_NOW+timedelta(minutes=5),today=FIXED_TODAY,force=True)
            self.assertEqual(scorer.call_count,0)
        self.assertEqual((again["headlines"],again["findings"],again["updated"]),(0,0,0))

    def test_freshness_gate_matches_radar_at_inclusive_cutoff_and_update_only_dates(self):
        from franky.scoring import freshness_evidence
        source=source_for("https://example.test/feed")
        date_for=lambda days:(FIXED_TODAY-timedelta(days=days)).isoformat()
        for published,updated,expected in [
            (date_for(60),"",False), (date_for(61),"",True),
            ("",date_for(60),False), ("",date_for(61),True),
            ("","",False), (date_for(1),date_for(100),False),
            (date_for(-1),"",False), ("","bad",False)
        ]:
            item={"title":"Synthetic item","description":"Brief","text":"","published":published,
                  "feed_updated":updated,"published_source":"feed:entry" if published else "unknown"}
            days,stale=freshness_evidence(item,FIXED_TODAY)
            if not published:
                self.assertIsNone(days)
            self.assertEqual(stale,expected)
            radar=assess(item,source,[],FIXED_TODAY)
            self.assertEqual((radar["freshness_days"],radar["stale"]),(days,stale))
