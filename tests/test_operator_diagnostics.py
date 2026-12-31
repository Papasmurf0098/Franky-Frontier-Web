"""A partial read must be disclosed from collector through report and job output."""
import io
import json
import os
import unittest
from contextlib import redirect_stdout
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from franky.__main__ import _print_result
from franky.scanner import run_scan
from franky.site import build_site
from .helpers import FIXED_NOW, FIXED_TODAY, FakeSite, FEED_HEADERS, LONG_TEXT, quick_fetcher, rss, source_for, temp_store


class OperatorDiagnostics(unittest.TestCase):
    def setUp(self):
        self.store = temp_store(self)
        self.site = FakeSite({"/robots.txt": "User-agent: *\nAllow: /\n"})
        self.addCleanup(self.site.close)
        self.date = "Wed, 04 Nov 2026 10:00:00 GMT"
        self.source = source_for(self.site.base + "/feed", read_articles=True, cadence_hours=1)
        self.site.routes["/feed"] = (200, rss(
            ("Build a new agent app", self.site.base + "/good", self.date, LONG_TEXT * 5),
            ("Deferred", self.site.base + "/later", self.date, "")), FEED_HEADERS)
        self.site.routes["/later"] = (503, "Temporary")
        self.summary = self.store.data_dir / "job-summary.md"

    def scan(self, now=FIXED_NOW):
        return run_scan(self.store, [self.source], fetcher=quick_fetcher(attempts=1),
                        now=now, today=FIXED_TODAY)

    def job_output(self, result):
        self.summary.unlink(missing_ok=True)
        stdout = io.StringIO()
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "GITHUB_STEP_SUMMARY": str(self.summary)}), redirect_stdout(stdout):
            _print_result(result)
        return stdout.getvalue(), self.summary.read_text()

    def test_partial_read_warns_in_cli_and_job_summary(self):
        result = self.scan()
        self.assertEqual((result["headlines"], result["findings"]), (1, 1))
        self.assertTrue(result["sources"][0]["coverage_partial"])
        log, summary = self.job_output(result)
        self.assertIn("::warning::Source Test Source: partial content coverage", log)
        self.assertIn("| Test Source | ok (partial content coverage) |", summary)
        self.assertNotIn("Build a new agent app", log + summary)

    def test_generated_memo_names_partially_read_source_without_claiming_failure(self):
        result = self.scan()
        self.assertEqual((result["headlines"], result["findings"]), (1, 1))
        self.assertTrue(result["report"])
        report = Path(result["report"]).read_text()
        self.assertIn("Partially read: Test Source. Coverage is incomplete.", report)
        self.assertNotIn("could not be checked this run", report)

    def test_recovery_does_not_leave_partial_warning(self):
        self.scan()
        self.site.routes["/feed"] = (200, rss(
            ("Build a new agent app", self.site.base + "/good", self.date, LONG_TEXT * 5)), FEED_HEADERS)
        result = self.scan(FIXED_NOW + timedelta(hours=1))
        self.assertEqual((result["headlines"], result["findings"]), (0, 0))
        log, summary = self.job_output(result)
        self.assertNotIn("partial content coverage", log + summary)
        self.assertIn("| Test Source | ok |", summary)

    def test_not_due_preserves_previous_partial_health_without_claiming_new_partial_read(self):
        first = self.scan()
        self.assertTrue(first["sources"][0]["coverage_partial"])
        requests = len(self.site.requests)
        result = self.scan(FIXED_NOW + timedelta(minutes=30))
        self.assertEqual(result["status"], "nothing_due")
        self.assertEqual(len(self.site.requests), requests)
        self.assertTrue(self.store.dashboard_data()["sources"][0]["coverage_partial"])
        log, summary = self.job_output(result)
        self.assertIn("| Test Source | not_due |", summary)
        self.assertNotIn("partial content coverage", log + summary)

    def test_total_failure_is_not_a_partial_read(self):
        self.scan()
        self.site.routes["/feed"] = (503, "Temporary")
        result = self.scan(FIXED_NOW + timedelta(hours=1))
        self.assertEqual(result["status"], "failed")
        self.assertFalse(result["sources"][0]["coverage_partial"])
        log, summary = self.job_output(result)
        self.assertIn("::warning::Source Test Source: error", log)
        self.assertIn("| Test Source | error |", summary)
        self.assertNotIn("partial content coverage", log + summary)

    def test_report_write_failure_warns_but_preserves_output_and_links(self):
        # A directory at the exact memo path causes an actual write failure.
        path = self.store.reports_dir / "FF-2026-11-04-120000.md"
        path.mkdir()
        result = self.scan()
        self.assertEqual((result["headlines"], result["findings"]), (1, 1))
        self.assertEqual(result["report"], "")
        self.assertTrue(result["report_warning"])
        log, summary = self.job_output(result)
        self.assertIn("::warning::Memo was not written; saved findings are still available.", log)
        self.assertIn("Memo was not written; saved findings are still available.", summary)
        self.assertNotIn(str(path), log + summary)
        out = self.store.data_dir / "built"
        build_site(self.store, Path(__file__).resolve().parent.parent / "site", out,
                   now=FIXED_NOW + timedelta(hours=1), sources=[self.source])
        data = json.loads((out / "data.json").read_text())
        self.assertEqual(len(data["findings"]), 1)
        self.assertEqual(data["summaries"][0]["link_to_report"], "")
        self.assertEqual(data["scanHistory"][0]["report"], "")
