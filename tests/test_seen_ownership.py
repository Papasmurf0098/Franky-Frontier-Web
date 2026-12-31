"""A replay must not invent an update when two source records share one URL."""
import json
import unittest
from datetime import timedelta

from franky.scanner import run_scan, _remember
from franky.scanner import fingerprint
from franky import adapters
from .helpers import FIXED_NOW, FakeSite, source_for, temp_store, quick_fetcher


class SeenOwnership(unittest.TestCase):
    def setUp(self):
        self.store = temp_store(self)
        self.site = FakeSite({"/robots.txt": "User-agent: *\nAllow: /\n"})
        self.addCleanup(self.site.close)

    def source(self, path, **overrides):
        values = dict(kind="api", adapter="hacker_news", name=path, trust_tier="Tier 1", cadence_hours=1)
        values.update(overrides)
        return source_for(self.site.base + "/" + path, **values)

    def hit(self, name, text, url="https://example.test/local-agent", story_id="123"):
        return {"title": name, "objectID": story_id, "url": url, "created_at": "2026-11-04T10:00:00Z",
                "points": 340, "num_comments": 40, "story_text": text}

    def respond(self, path, *hits):
        self.site.routes["/" + path] = (200, json.dumps({"hits": list(hits)}), {"Content-Type": "application/json"})

    def run_at(self, sources, time):
        return run_scan(self.store, sources, fetcher=quick_fetcher(), now=time, today=time.date())

    def stored_urls(self):
        with self.store.reader() as conn:
            return [row["url"] for row in conn.execute("SELECT url FROM headlines ORDER BY url")]

    def assert_same_url_replay(self, second_is_wire):
        a = self.source("a")
        b = self.source("b", trust_tier="Tier 3", wire_only=second_is_wire)
        winner = self.hit("Show HN: Free local agent app", "We built a free local agent app you can download today.")
        other = self.hit("Different reporting on the same agent", "A separate summary of the local agent.")
        self.respond("a", winner)
        self.respond("b", other)
        first = self.run_at([a, b], FIXED_NOW)
        self.assertEqual((first["findings"], first["headlines"]), (1, 1))
        seen = self.store.seen_item(winner["url"])
        normalized = adapters.hacker_news({"hits": [winner]})[0]
        self.assertEqual(seen["source_url"], a["url"])
        self.assertEqual(seen["outcome"], "stored")
        self.assertEqual(seen["fingerprint"], fingerprint(normalized["title"], normalized["summary"]))
        later = FIXED_NOW + timedelta(hours=2)
        replay = self.run_at([a, b], later)
        self.assertEqual((replay["findings"], replay["updated"], replay["headlines"]), (0, 0, 0))
        self.assertEqual(self.stored_urls(), [winner["url"]])
        self.assertEqual(self.store.seen_item(winner["url"]), seen)

    def test_scored_and_wire_same_url_do_not_create_false_update(self):
        self.assert_same_url_replay(second_is_wire=True)

    def test_ranked_and_merged_same_url_do_not_create_false_update(self):
        self.assert_same_url_replay(second_is_wire=False)

    def test_same_api_duplicate_canonical_urls_do_not_consume_unique_cap_or_replay(self):
        source = self.source("a", max_items=2, wire_only=True)
        first = self.hit("A local agent", "First source-ranked record", "https://example.test/agent")
        duplicate = self.hit("A different description", "Duplicate external article", "https://example.test/agent?utm_source=hn", "124")
        next_item = self.hit("A second local tool", "Independent second source-ranked URL", "https://example.test/second", "125")
        self.respond("a", first, duplicate, next_item)
        result = self.run_at([source], FIXED_NOW)
        self.assertEqual(result["headlines"], 2)
        self.assertEqual(self.stored_urls(), ["https://example.test/agent", "https://example.test/second"])
        normalized = adapters.hacker_news({"hits": [first]})[0]
        seen = self.store.seen_item(first["url"])
        self.assertEqual(seen["fingerprint"], fingerprint(normalized["title"], normalized["summary"]))
        replay = self.run_at([source], FIXED_NOW + timedelta(hours=2))
        self.assertEqual((replay["headlines"], replay["findings"], replay["updated"]), (0, 0, 0))
        self.assertEqual(replay["sources"][0]["emitted"], 0)

    def test_different_owner_cannot_overwrite_seen_identity(self):
        a = self.source("a")
        b = self.source("b", wire_only=True)
        url = "https://example.test/agent"
        with self.store.transaction() as conn:
            _remember(conn, {"source": a, "item": {"url": url, "fingerprint": "first"}}, "stored", FIXED_NOW)
            _remember(conn, {"source": b, "item": {"url": url, "fingerprint": "other"}}, "wire", FIXED_NOW + timedelta(hours=2))
        seen = self.store.seen_item(url)
        self.assertEqual((seen["source_url"], seen["fingerprint"], seen["outcome"]), (a["url"], "first", "stored"))
        self.assertEqual(seen["first_seen"], seen["last_seen"])

    def test_wire_first_in_same_scan_keeps_wire_provenance_and_radar_owner(self):
        wire = self.source("wire", trust_tier="Tier 3", wire_only=True)
        radar = self.source("radar")
        a = self.hit("First Wire description", "Separate article note")
        b = self.hit("Show HN: Free local agent app", "We built a free local agent app you can download today.")
        self.respond("wire", a)
        self.respond("radar", b)
        first = self.run_at([wire, radar], FIXED_NOW)
        self.assertEqual((first["headlines"], first["findings"]), (1, 1))
        with self.store.reader() as conn:
            wire_source = conn.execute("SELECT source_name FROM headlines").fetchone()[0]
            radar_source = conn.execute("SELECT source_name FROM findings").fetchone()[0]
        self.assertEqual((wire_source, radar_source), ("wire", "radar"))
        seen = self.store.seen_item(a["url"])
        self.assertEqual((seen["source_url"], seen["outcome"]), (radar["url"], "stored"))
        replay = self.run_at([wire, radar], FIXED_NOW + timedelta(hours=2))
        self.assertEqual((replay["headlines"], replay["updated"], replay["findings"]), (0, 0, 0))

    def test_fresh_wire_wins_over_a_stale_copy_in_same_scan(self):
        stale = self.source("stale")
        wire = self.source("wire", wire_only=True)
        old = self.hit("Old article", "An old copy")
        old["created_at"] = "2025-11-04T10:00:00Z"
        recent = self.hit("Fresh catalog mention", "A fresh description")
        self.respond("stale", old)
        self.respond("wire", recent)
        result = self.run_at([stale, wire], FIXED_NOW)
        self.assertEqual((result["stale"], result["headlines"]), (1, 1))
        seen = self.store.seen_item(recent["url"])
        self.assertEqual((seen["source_url"], seen["outcome"]), (wire["url"], "wire"))
        replay = self.run_at([stale, wire], FIXED_NOW + timedelta(hours=2))
        self.assertEqual((replay["headlines"], replay["updated"], replay["findings"]), (0, 0, 0))

    def test_same_feed_duplicate_canonical_urls_do_not_consume_unique_cap_or_replay(self):
        from .helpers import rss, FEED_HEADERS
        base = self.site.base
        source = source_for(base + "/feed", kind="feed", name="Feed", max_items=2, cadence_hours=1, wire_only=True)
        date = "Wed, 04 Nov 2026 10:00:00 GMT"
        self.site.routes["/feed"] = (200, rss(
            ("First local agent", base + "/agent", date, "First ranked description"),
            ("Repeated alternate title", base + "/agent?utm_source=feed", date, "Duplicate description"),
            ("Second local tool", base + "/second", date, "Independent article"),
        ), FEED_HEADERS)
        first = self.run_at([source], FIXED_NOW)
        self.assertEqual(first["headlines"], 2)
        self.assertEqual(self.stored_urls(), [base + "/agent", base + "/second"])
        seen = self.store.seen_item(base + "/agent")
        self.assertEqual(seen["fingerprint"], fingerprint("First local agent", "First ranked description"))
        replay = self.run_at([source], FIXED_NOW + timedelta(hours=2))
        self.assertEqual(replay["sources"][0]["emitted"], 0)
        self.assertEqual((replay["headlines"], replay["findings"], replay["updated"]), (0, 0, 0))
        self.assertEqual(self.site.hits("/agent"), 0)
        self.assertEqual(self.site.hits("/second"), 0)

    def test_wire_first_previous_scan_can_be_promoted_by_radar_source_once(self):
        wire = self.source("wire", wire_only=True)
        radar = self.source("radar")
        hit = self.hit("Show HN: Free local agent app", "We built a free local agent app you can download today.")
        self.respond("wire", hit)
        self.respond("radar", hit)
        first = self.run_at([wire], FIXED_NOW)
        self.assertEqual((first["headlines"], first["findings"]), (1, 0))
        before = self.store.seen_item(hit["url"])
        later = FIXED_NOW + timedelta(hours=2)
        second = self.run_at([wire, radar], later)
        self.assertEqual((second["headlines"], second["findings"], second["updated"]), (0, 1, 0))
        after = self.store.seen_item(hit["url"])
        self.assertEqual((after["source_url"], after["outcome"], after["first_seen"]),
                         (radar["url"], "stored", before["first_seen"]))
        with self.store.reader() as conn:
            self.assertEqual(conn.execute("SELECT source_name FROM headlines").fetchone()[0], "wire")
            self.assertEqual(conn.execute("SELECT source_name FROM findings").fetchone()[0], "radar")
        third = self.run_at([wire, radar], later + timedelta(hours=2))
        self.assertEqual((third["headlines"], third["findings"], third["updated"]), (0, 0, 0))

    def test_existing_radar_finding_is_not_promoted_from_corrupt_wire_outcome(self):
        radar = self.source("radar")
        other = self.source("other", trust_tier="Tier 3")
        hit = self.hit("Show HN: Free local agent app", "We built a free local agent app you can download today.")
        self.respond("radar", hit)
        self.respond("other", self.hit("Different title", "A different description"))
        self.run_at([radar], FIXED_NOW)
        # Reproduce the old inconsistency only in disposable test data.
        with self.store.transaction() as conn:
            conn.execute("UPDATE seen_items SET outcome='wire' WHERE url=?", (hit["url"],))
        later = self.run_at([other], FIXED_NOW + timedelta(hours=2))
        self.assertEqual((later["headlines"], later["findings"], later["updated"]), (0, 0, 0))
        with self.store.reader() as conn:
            self.assertEqual(conn.execute("SELECT source_name FROM findings").fetchone()[0], "radar")

    def test_later_different_feed_does_not_replace_existing_radar_owner(self):
        from .helpers import rss, FEED_HEADERS, LONG_TEXT
        base = self.site.base
        a = source_for(base + "/a", name="First", cadence_hours=1, read_articles=False)
        b = source_for(base + "/b", name="Second", cadence_hours=1, read_articles=False)
        date = "Wed, 04 Nov 2026 10:00:00 GMT"
        self.site.routes["/a"] = (200, rss(("New free local agent app", base + "/article", date, LONG_TEXT)), FEED_HEADERS)
        self.site.routes["/b"] = (200, rss(("Different local agent title", base + "/article", date, LONG_TEXT + " Other wording")), FEED_HEADERS)
        first = self.run_at([a], FIXED_NOW)
        self.assertEqual(first["findings"], 1)
        later = self.run_at([a,b], FIXED_NOW + timedelta(hours=2))
        self.assertEqual((later["headlines"], later["findings"], later["updated"]), (0, 0, 0))
        with self.store.reader() as conn:
            self.assertEqual(conn.execute("SELECT source_name FROM findings").fetchone()[0], "First")

    def test_previous_wire_feed_can_be_claimed_by_independent_radar_feed(self):
        from .helpers import rss, FEED_HEADERS, LONG_TEXT
        base = self.site.base
        wire = source_for(base + "/wire", name="Wire", cadence_hours=1, wire_only=True)
        radar = source_for(base + "/radar", name="Radar", cadence_hours=1, read_articles=False)
        date = "Wed, 04 Nov 2026 10:00:00 GMT"
        body = rss(("New free local agent app", base + "/article", date, LONG_TEXT))
        self.site.routes["/wire"] = (200, body, FEED_HEADERS)
        self.site.routes["/radar"] = (200, body, FEED_HEADERS)
        self.run_at([wire], FIXED_NOW)
        next_run = self.run_at([wire, radar], FIXED_NOW + timedelta(hours=2))
        self.assertEqual((next_run["headlines"], next_run["findings"]), (0, 1))
        self.assertEqual(self.store.seen_item(base + "/article")["source_url"], radar["url"])
        changed = rss(("New free local agent app version two", base + "/article", date, LONG_TEXT + " Revised."))
        self.site.routes["/radar"] = (200, changed, FEED_HEADERS)
        update = self.run_at([wire, radar], FIXED_NOW + timedelta(hours=4))
        self.assertEqual((update["headlines"], update["findings"], update["updated"]), (0, 0, 1))
        with self.store.reader() as conn:
            self.assertEqual(conn.execute("SELECT source_name FROM headlines").fetchone()[0], "Wire")

    def test_wire_only_api_caps_match_existing_requested_limits(self):
        from pathlib import Path
        from urllib.parse import parse_qs, urlsplit
        from franky.scanner import load_sources
        sources = load_sources(Path(__file__).resolve().parent.parent / "config" / "sources.json")
        expected = {"Hugging Face: Daily papers": 30, "Hacker News: LLMs": 20,
                    "Hacker News: Claude, GPT and Gemini": 20, "Hugging Face: Trending models": 20}
        observed = {}
        for source in sources:
            if source["name"] not in expected:
                continue
            self.assertEqual(source["kind"], "api")
            self.assertTrue(source.get("wire_only"))
            query = parse_qs(urlsplit(source["url"]).query)
            requested = int((query.get("limit") or query.get("hitsPerPage"))[0])
            self.assertEqual(source["max_items"], requested)
            observed[source["name"]] = requested
        self.assertEqual(observed, expected)

    def test_daily_papers_full_requested_batch_remains_wire_only_and_replay_quiet(self):
        from pathlib import Path
        from franky.scanner import load_sources
        source = next(s for s in load_sources(Path(__file__).resolve().parent.parent / "config" / "sources.json")
                      if s["name"] == "Hugging Face: Daily papers")
        source = dict(source, url=self.site.base + "/papers", cadence_hours=1)
        papers = [{"paper": {"id": "2611.%05d" % i, "title": "Research report %d" % i,
                            "summary": "Synthetic paper abstract %d" % i, "submittedOnDailyAt": "2026-11-04T10:00:00Z"}}
                  for i in range(30)]
        self.site.routes["/papers"] = (200, json.dumps(papers), {"Content-Type": "application/json"})
        first = self.run_at([source], FIXED_NOW)
        self.assertEqual((first["headlines"], first["findings"], first["watchlist"]), (30, 0, 0))
        self.assertEqual(self.site.hits("/papers"), 1)
        replay = self.run_at([source], FIXED_NOW + timedelta(hours=2))
        self.assertEqual((replay["headlines"], replay["findings"], replay["updated"]), (0, 0, 0))
        self.assertEqual(self.site.hits("/papers"), 2)
