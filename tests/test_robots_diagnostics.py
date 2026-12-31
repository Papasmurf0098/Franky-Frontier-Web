"""Robots diagnostics distinguish refusal reasons without exposing policy text."""
import unittest

from franky.fetcher import FetchError
from franky.scanner import run_scan

from .helpers import FakeSite, FIXED_NOW, FIXED_TODAY, quick_fetcher, source_for, temp_store


class RobotsDiagnostics(unittest.TestCase):
    def setUp(self):
        self.site = FakeSite({"/feed": "must not fetch"})
        self.addCleanup(self.site.close)

    def test_rejected_policy_categories_stay_distinct_and_fail_closed(self):
        cases = (
            (b"User-agent: *\nDisallow: /\xff", "invalid UTF-8"),
            ("<html>PRIVATE_MARKER</html>", "not a plain rules document"),
            ("User-agent: *\nDisallow PRIVATE_MARKER", "malformed directive"),
            ("User-agent: PRIVATE_MARKER/1.0\nDisallow: /", "invalid user-agent"),
            ("User-agent: *\nAllow: PRIVATE_MARKER", "invalid rule path"),
            ("User-agent: *\nDisallow: /PRIVATE_MARKER%XZ", "invalid percent escape"),
            ("PRIVATE_MARKER: unknown", "no recognizable rules"),
            ("User-agent: *\n<PRIVATE_MARKER>", "unexpected document"),
        )
        for body, category in cases:
            with self.subTest(category=category):
                self.site.routes["/robots.txt"] = (200, body, {"Content-Type": "text/plain"})
                fetcher = quick_fetcher()
                before = self.site.hits("/robots.txt")
                for _ in range(2):
                    with self.assertRaises(FetchError) as caught:
                        fetcher.get(self.site.base + "/feed")
                    reason = caught.exception.reason
                    self.assertIn(category, reason)
                    self.assertNotIn("PRIVATE_MARKER", reason)
                    self.assertFalse(caught.exception.retryable)
                self.assertEqual(self.site.hits("/robots.txt"), before + 1)
                self.assertEqual(self.site.hits("/feed"), 0)

    def test_rejection_reason_is_saved_in_public_source_health(self):
        self.site.routes["/robots.txt"] = "User-agent: PRIVATE_MARKER/2.0\nDisallow: /"
        store = temp_store(self)
        source = source_for(self.site.base + "/feed")
        result = run_scan(store, [source], fetcher=quick_fetcher(), now=FIXED_NOW, today=FIXED_TODAY)
        self.assertEqual(result["status"], "failed")
        health = store.dashboard_data()["sources"][0]
        self.assertEqual(health["status"], "error")
        self.assertIn("invalid user-agent", health["detail"])
        self.assertNotIn("PRIVATE_MARKER", health["detail"])
        self.assertEqual(self.site.hits("/feed"), 0)
