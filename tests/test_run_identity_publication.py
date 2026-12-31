"""Publication uses calendar-valid saved identifiers and numeric suffix ordering."""
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json

from franky.site import build_site, MAX_REPORTS
from franky.scan_history import summarize_source_history
from .helpers import FIXED_NOW, temp_store
from .test_scan_history import run_row, sid, BASE

class RunIdentityPublication(TestCase):
    def test_strict_calendar_and_clock_validation(self):
        from franky.scan_history import run_id_order
        for ident in ("FF-2026-02-30-010000", "FF-2026-13-01-010000",
                      "FF-2026-12-30-246000", "FF-2026-12-30-126000",
                      "FF-2026-12-30-125960", "FF-２０２６-12-30-010000",
                      "FF-0000-12-30-000000", "FF-2026-12-30-010000-123456"):
            self.assertIsNone(run_id_order(ident),ident)
        self.assertLess(run_id_order("FF-2024-02-29-123456-9"),run_id_order("FF-2024-02-29-123456-10"))

    def test_malformed_rows_cannot_displace_valid_recent_history_and_memo(self):
        store=temp_store(self)
        start=FIXED_NOW-timedelta(days=1)
        good=[sid(start+timedelta(minutes=i)) for i in range(55)]
        with store.transaction() as conn:
            for i,ident in enumerate(good):
                run_row(conn,ident,start+timedelta(minutes=i),findings=1)
            for i in range(55):
                run_row(conn,"FF-2026-02-30-010000-"+str(i+2),FIXED_NOW-timedelta(minutes=5),findings=25)
        data=store.dashboard_data(as_of=FIXED_NOW)
        self.assertEqual(store.latest_run_id(),good[-1])
        self.assertEqual([r["run_id"] for r in data["scanHistory"]],good[-50:][::-1])
        self.assertEqual([r["run_id"] for r in data["summaries"]],good[-50:][::-1])

    def test_numeric_suffix_even_if_legacy_suffix_has_leading_zeros(self):
        store=temp_store(self);start=FIXED_NOW-timedelta(hours=1);base=sid(start)
        with store.transaction() as conn:
            for suffix in ("-00002","-9","-10"):
                run_row(conn,base+suffix,start,findings=1)
        self.assertEqual(store.latest_run_id(),base+"-10")
        data=store.dashboard_data(as_of=FIXED_NOW)
        self.assertEqual([r["run_id"] for r in data["scanHistory"]],[base+"-10",base+"-9",base+"-00002"])

    def test_summary_does_not_count_invalid_calendar_attempt_as_source_check(self):
        sources=[{"name":"P","url":"https://example.test/feed"}]
        outcomes=json.dumps([{"name":"P","url":sources[0]["url"],"status":"ok","seen":1,"emitted":1}])
        rows=[{"run_id":"FF-2026-02-30-010000","sources_json":outcomes},{"run_id":"FF-2026-02-28-010000","sources_json":outcomes}]
        result=summarize_source_history(rows,sources)[sources[0]["url"]]
        self.assertEqual(result["attempts"],1)
        self.assertEqual(result["exact"]["read"],1)

    def test_report_cap_retains_numeric_newest_and_ignores_invalid_files(self):
        store=temp_store(self);start=FIXED_NOW-timedelta(hours=1);base=sid(start)
        with store.transaction() as conn:
            for n in range(1,MAX_REPORTS+8):
                ident=base if n==1 else base+"-"+str(n)
                run_row(conn,ident,start,findings=1,report=ident+".md")
                (store.reports_dir/(ident+".md")).write_text("Synthetic",encoding="utf-8")
        (store.reports_dir/"FF-2099-02-30-010000.md").write_text("Invalid",encoding="utf-8")
        (store.reports_dir/"FF-2099-01-01-010000.md").symlink_to(store.reports_dir/(base+".md"))
        with TemporaryDirectory() as tmp:
            out=build_site(store,BASE/"site",Path(tmp)/"dist",now=FIXED_NOW)
            names={f.stem for f in (out/"reports").glob("*.md")}
            expected={base+"-"+str(n) for n in range(8,MAX_REPORTS+8)}
            self.assertEqual(names,expected)
            data=json.loads((out/"data.json").read_text())
            self.assertEqual(data["scanHistory"][0]["report"],"reports/"+base+"-"+str(MAX_REPORTS+7)+".md")
