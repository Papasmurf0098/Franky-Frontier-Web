"""Atom modification times are not publication timestamps (RFC 4287)."""
import unittest
from datetime import timedelta

from franky.parsing import parse_feed
from franky.scanner import run_scan
from franky.scoring import assess
from .helpers import FIXED_NOW, FIXED_TODAY, FakeSite, quick_fetcher, source_for, temp_store


def atom(*rows):
    items = []
    for title, url, published, updated in rows:
        pub = "<published>%s</published>" % published if published else ""
        update = "<updated>%s</updated>" % updated if updated else ""
        items.append('<entry><title>%s</title><id>%s</id><link href="%s"/>%s%s<summary>Release notes</summary></entry>' %
                     (title, url, url, pub, update))
    return '<feed xmlns="http://www.w3.org/2005/Atom">' + "".join(items) + "</feed>"


class AtomDateProvenance(unittest.TestCase):
    def test_updated_only_is_ranked_for_feed_cap_without_inventing_publication(self):
        rows = parse_feed(atom(
            ("Earlier", "https://a.test/one", "", "2026-11-03T10:00:00Z"),
            ("Latest", "https://a.test/two", "", "2026-11-03T11:00:00Z"),
            ("Undated", "https://a.test/three", "", ""),
        ), "https://a.test/feed", 1)
        self.assertEqual(rows[0]["title"], "Latest")
        self.assertEqual((rows[0]["published"], rows[0]["published_at"]), ("", ""))
        self.assertEqual((rows[0]["feed_updated"], rows[0]["feed_updated_at"]),
                         ("2026-11-03", "2026-11-03T11:00:00Z"))

    def test_explicit_published_precedes_modified_date(self):
        row = parse_feed(atom(("Entry", "https://a.test/first",
                               "2026-11-01T07:00:00Z", "2026-11-03T11:00:00Z")),
                         "https://a.test/feed", 5)[0]
        self.assertEqual((row["published"], row["published_at"]), ("2026-11-01","2026-11-01T07:00:00Z"))
        self.assertEqual(row["feed_updated"],"2026-11-03")

    def test_recent_update_without_publication_does_not_receive_freshness_bonus(self):
        source = source_for("https://a.test/feed")
        item = {"title":"Run a model locally","description":"Release","text":"","published":"",
                "published_source":"unknown","feed_updated":"2026-11-03"}
        assessment = assess(item,source,[],FIXED_TODAY)
        self.assertEqual(assessment["breakdown"]["freshness"],3)
        self.assertIsNone(assessment["freshness_days"])
        self.assertFalse(assessment["stale"])
        self.assertTrue(assess(dict(item,feed_updated="2026-01-01"),source,[],FIXED_TODAY)["stale"])
        explicit = dict(item,published="2026-11-03",published_source="feed:entry",feed_updated="2026-01-01")
        self.assertFalse(assess(explicit,source,[],FIXED_TODAY)["stale"])
        self.assertEqual(assess(explicit,source,[],FIXED_TODAY)["breakdown"]["freshness"],5)

    def test_wire_update_date_is_context_not_publication_and_old_updates_stay_out(self):
        store = temp_store(self)
        site = FakeSite({"/robots.txt": (200,"User-agent: *\nAllow: /\n",{"Content-Type":"text/plain"})})
        self.addCleanup(site.close)
        url = site.base + "/feed"
        one, two, three = [site.base + path for path in ("/recent", "/old", "/explicit")]
        body = atom(("Recent",one,"","2026-11-03T10:00:00Z"),
                    ("Old",two,"","2026-01-01T10:00:00Z"),
                    ("Known",three,"2026-11-02T08:00:00Z","2026-11-03T10:00:00Z"))
        site.routes["/feed"] = (200,body,{"Content-Type":"application/atom+xml"})
        source = source_for(url,wire_only=True)
        first = run_scan(store,[source],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((first["headlines"],first["findings"]),(2,0))
        with store.reader() as conn:
            rows = {r["url"]:dict(r) for r in conn.execute("SELECT * FROM headlines")}
            self.assertNotIn(two,rows)
            self.assertEqual((rows[one]["date"],rows[one]["published_at"]),("",""))
            self.assertIn("Feed modified 2026-11-03",rows[one]["signal"])
            self.assertIn("publication date not supplied",rows[one]["signal"])
            self.assertEqual((rows[three]["date"],rows[three]["published_at"]),("2026-11-02","2026-11-02T08:00:00Z"))
            self.assertEqual(rows[three]["signal"],"")
        # Changing only the update timestamp does not make unchanged text new.
        site.routes["/feed"] = (200,body.replace("2026-11-03T10:00:00Z","2026-11-04T10:00:00Z"),{"Content-Type":"application/atom+xml"})
        again=run_scan(store,[source],fetcher=quick_fetcher(),force=True,now=FIXED_NOW+timedelta(days=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual(again["headlines"],0)
        self.assertEqual(site.hits("/recent")+site.hits("/old")+site.hits("/explicit"),0)

    def test_thread_update_extension_is_not_an_atom_entry_modification_date(self):
        feed = ('<feed xmlns="http://www.w3.org/2005/Atom" xmlns:thr="http://purl.org/syndication/thread/1.0">'
                '<entry><title>Entry</title><link href="https://a.test/entry"/>'
                '<thr:updated>2026-11-03T10:00:00Z</thr:updated>'
                '<updated>2026-10-01T10:00:00Z</updated></entry></feed>')
        row = parse_feed(feed, "https://a.test/feed")[0]
        self.assertEqual(row["feed_updated"],"2026-10-01")
        extension_only = feed.replace("<updated>2026-10-01T10:00:00Z</updated>","")
        self.assertEqual(parse_feed(extension_only,"https://a.test/feed")[0]["feed_updated"],"")

    def test_radar_saved_note_qualifies_unknown_publication(self):
        store = temp_store(self)
        site = FakeSite({"/robots.txt": (200,"User-agent: *\nAllow: /\n",{"Content-Type":"text/plain"})})
        self.addCleanup(site.close)
        body = atom(("New AI agent app available to run locally","%s/tool" % site.base,"","2026-11-02T10:00:00Z"))
        site.routes["/feed"] = (200,body,{"Content-Type":"application/atom+xml"})
        source = source_for(site.base+"/feed",read_articles=False)
        result = run_scan(store,[source],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(result["findings"],1)
        with store.reader() as conn:
            row = dict(conn.execute("SELECT * FROM findings").fetchone())
            self.assertEqual(row["date"],str(FIXED_TODAY))
            self.assertIn("publication date not supplied",row["notes"])
            self.assertIn("Feed modified 2026-11-02",row["notes"])
        self.assertEqual(site.hits("/tool"),0)

    def test_implausible_future_dates_cannot_take_limited_feed_slots(self):
        rows = parse_feed(atom(
            ("Future publish", "https://a.test/future", "2027-01-01T01:00:00Z", ""),
            ("Future update", "https://a.test/update", "", "2027-01-01T02:00:00Z"),
            ("Tomorrow okay", "https://a.test/tomorrow", "2026-11-04T10:00:00Z", ""),
            ("Today", "https://a.test/today", "2026-11-03T10:00:00Z", ""),
        ), "https://a.test/feed", 2, today=FIXED_TODAY)
        self.assertEqual([r["title"] for r in rows],["Tomorrow okay","Today"])

    def test_pipeline_applies_same_date_guard_before_source_cap(self):
        store=temp_store(self)
        site=FakeSite({"/robots.txt":(200,"User-agent: *\nAllow: /\n",{"Content-Type":"text/plain"})})
        self.addCleanup(site.close)
        body=atom(("Future",site.base+"/future","2027-01-01T10:00:00Z",""),
                  ("Future updated",site.base+"/updated","","2027-01-01T11:00:00Z"),
                  ("Usable release",site.base+"/valid","2026-11-03T10:00:00Z",""))
        site.routes["/feed"]=(200,body,{"Content-Type":"application/atom+xml"})
        source=source_for(site.base+"/feed",wire_only=True,max_items=1)
        result=run_scan(store,[source],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(result["headlines"],1)
        with store.reader() as conn:
            self.assertEqual(conn.execute("SELECT url FROM headlines").fetchone()[0],site.base+"/valid")
