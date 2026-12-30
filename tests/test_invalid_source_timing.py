"""Bad recorded scheduling state cannot bypass a wait or stop healthy sources."""
import json
import unittest
from datetime import timedelta

from franky.scanner import circuit_open, run_scan, source_due
from .helpers import FIXED_NOW, FakeSite, quick_fetcher, source_for, temp_store
from .test_api_sources import JSON_HEADERS, ROBOTS_OK


def source(site, suffix, name):
    return source_for(site.base+suffix,kind="api",adapter="hacker_news",name=name,cadence_hours=1)


class InvalidSourceTiming(unittest.TestCase):
    def test_bad_timestamps_never_become_eligibility_or_crash(self):
        s={"cadence_hours":2}
        for key in ("last_checked","circuit_open_until","retry_not_before"):
            for value in ("bad","2026-11-04","2026-11-04T12:00:00",12,True):
                with self.subTest(key=key,value=value):
                    due,reason=source_due(s,{key:value},FIXED_NOW)
                    self.assertFalse(due)
                    self.assertIn("invalid",reason.lower())
        self.assertTrue(circuit_open({"circuit_open_until":"2026-11-04T12:00:00"},FIXED_NOW))
        self.assertTrue(circuit_open({"circuit_open_until":"bad"},FIXED_NOW))
        self.assertFalse(circuit_open({"circuit_open_until":""},FIXED_NOW))
        self.assertFalse(source_due(s,{"last_checked":"9999-12-31T23:59:59Z"},FIXED_NOW)[0])
        self.assertFalse(source_due(s,{"retry_not_before":"9999-12-31T23:59:59-01:00"},FIXED_NOW)[0])
        self.assertTrue(source_due(s,{},FIXED_NOW)[0])
        self.assertTrue(source_due(s,{"last_checked":"2026-11-04T04:00:00-05:00"},FIXED_NOW)[0])

    def test_malformed_retired_authority_wait_defers_sibling_even_forced_and_healthy_host_runs(self):
        store=temp_store(self)
        bad=FakeSite(dict(ROBOTS_OK,**{"/sibling":(200,json.dumps({"hits":[]}),JSON_HEADERS)}))
        healthy=FakeSite(dict(ROBOTS_OK,**{"/healthy":(200,json.dumps({"hits":[]}),JSON_HEADERS)}))
        self.addCleanup(bad.close);self.addCleanup(healthy.close)
        sibling=source(bad,"/sibling","Sibling")
        another=source(healthy,"/healthy","Healthy")
        with store.transaction() as conn:
            conn.execute("INSERT INTO source_state(url,name,status,retry_not_before) VALUES(?,?,?,?)",
                         (bad.base+"/retired","Retired","error","2026-11-04T12:00:00"))
            conn.execute("INSERT INTO source_state(url,name,status,retry_not_before) VALUES(?,?,?,?)",
                         ("https://[broken","Malformed retired","error","bad"))
        first=run_scan(store,[sibling,another],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_NOW.date(),force=True)
        self.assertEqual(bad.hits("/sibling"),0);self.assertEqual(bad.hits("/robots.txt"),0)
        self.assertEqual(healthy.hits("/healthy"),1)
        self.assertIn("invalid saved timing",first["summary"].lower())
        skipped=next(row for row in first["sources"] if row["name"]=="Sibling")
        self.assertTrue(skipped["timing_invalid"])
        self.assertIn("server",skipped["detail"].lower())
        self.assertNotIn("2026-11-04T12:00:00",skipped["detail"])
        nothing=run_scan(store,[sibling],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_NOW.date())
        self.assertEqual(nothing["status"],"nothing_due");self.assertIn("invalid saved timing",nothing["summary"].lower())
        # Repair the actual persisted value, not by bypassing the schedule.
        with store.transaction() as conn:
            conn.execute("UPDATE source_state SET retry_not_before='2026-11-04T13:00:00Z' WHERE name='Retired'")
        before=FIXED_NOW+timedelta(minutes=30)
        result=run_scan(store,[sibling],fetcher=quick_fetcher(),now=before,today=before.date())
        self.assertEqual(result["status"],"nothing_due");self.assertEqual(bad.hits("/sibling"),0)
        due=FIXED_NOW+timedelta(hours=1)
        result=run_scan(store,[sibling],fetcher=quick_fetcher(),now=due,today=due.date())
        self.assertEqual(bad.hits("/sibling"),1);self.assertEqual(result["sources"][0]["status"],"ok")

    def test_invalid_source_local_timing_does_not_block_healthy_sibling(self):
        store=temp_store(self)
        site=FakeSite(dict(ROBOTS_OK,**{"/bad":(200,json.dumps({"hits":[]}),JSON_HEADERS),"/good":(200,json.dumps({"hits":[]}),JSON_HEADERS)}))
        self.addCleanup(site.close)
        bad=source(site,"/bad","Bad");good=source(site,"/good","Good")
        for field in ("last_checked","circuit_open_until"):
            with store.transaction() as conn:
                conn.execute("DELETE FROM source_state WHERE url=?",(bad["url"],))
                conn.execute("INSERT INTO source_state(url,name,status,"+field+") VALUES(?,?,?,?)",
                             (bad["url"],"Bad","ok","2026-11-04T12:00:00"))
            result=run_scan(store,[bad,good],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_NOW.date(),force=True)
            self.assertEqual(site.hits("/bad"),0)
            self.assertIn("invalid saved timing",result["summary"].lower())
            self.assertEqual(store.source_state(bad["url"])[field],"2026-11-04T12:00:00")
        self.assertEqual(site.hits("/good"),2)

    def test_quiet_retry_note_and_ci_warning_distinguish_invalid_timing(self):
        import contextlib
        import io
        import os
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from franky.__main__ import _print_result
        store=temp_store(self);site=FakeSite(dict(ROBOTS_OK));self.addCleanup(site.close)
        a=source(site,"/a","A")
        with store.transaction() as conn:
            conn.execute("INSERT INTO source_state(url,name,status,retry_not_before) VALUES(?,?,?,?)",
                         (a["url"],"A","error","2026-11-04T14:00:00Z"))
        result=run_scan(store,[a],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_NOW.date())
        self.assertEqual(result["status"],"nothing_due");self.assertIn("1 source deferred by server Retry-After",result["summary"])
        with store.transaction() as conn:
            conn.execute("UPDATE source_state SET retry_not_before='INVALID-RAW' WHERE url=?",(a["url"],))
        blocked=run_scan(store,[a],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_NOW.date())
        with TemporaryDirectory() as tmp:
            target=Path(tmp)/"summary.md";output=io.StringIO()
            with patch.dict(os.environ,{"GITHUB_ACTIONS":"true","GITHUB_STEP_SUMMARY":str(target)}):
                with contextlib.redirect_stdout(output):
                    _print_result(blocked)
            self.assertIn("::warning::Source A: invalid saved timing",output.getvalue())
            self.assertIn("not_due (invalid timing)",target.read_text())
            self.assertNotIn("INVALID-RAW",output.getvalue()+target.read_text())
