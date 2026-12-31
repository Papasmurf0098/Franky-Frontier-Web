"""Published snapshot freshness and scan timing must not imply a running job."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class ScanFreshness(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_recent_snapshot_has_grace_and_overdue_slot_survives_next_boundary(self):
        self.check("""
            state.meta.generatedAt="2026-12-30T06:54:47Z";
            state.summaries=[{finishedAt:"2026-12-30T06:45:54Z",status:"completed"}];
            assert.equal(staleNotice(Date.parse("2026-12-30T09:37:00Z")),"");
            assert.equal(staleNotice(Date.parse("2026-12-30T10:22:59Z")),"");
            const delayed=staleNotice(Date.parse("2026-12-30T10:23:00Z"));
            assert.match(delayed,/No newer published snapshot/);
            assert.match(delayed,/2026-12-30.*09:23 UTC/);
            assert.doesNotMatch(delayed,/failed|running/i);
            assert.equal(staleNotice(Date.parse("2026-12-30T12:24:00Z")),delayed);
            state.meta.generatedAt="2026-12-30T12:28:00Z";
            assert.equal(staleNotice(Date.parse("2026-12-30T12:30:00Z")),"");
        """)

    def test_stale_recorded_scan_not_mislabeled_as_publication(self):
        self.check("""
            state.meta.generatedAt="2026-12-30T19:30:00Z";
            state.summaries=[{finishedAt:"2026-12-30T06:45:54Z",status:"completed"}];
            const result=staleNotice(Date.parse("2026-12-30T19:35:00Z"));
            assert.match(result,/Last recorded scan.*13 hours/);
            assert.doesNotMatch(result,/page was last updated/);
            assert.match(describeLastScan(),/Last recorded scan/);
            assert.match(snapshotStatus(),/Snapshot generated/);
        """)

    def test_schedule_grace_handles_utc_midnight_and_unknown_dates(self):
        self.check("""
            state.meta.generatedAt="2026-12-30T21:45:00Z";state.summaries=[];
            assert.equal(staleNotice(Date.parse("2026-12-31T01:22:59Z")),"");
            assert.match(staleNotice(Date.parse("2026-12-31T01:23:00Z")),/2026-12-31.*00:23 UTC/);
            state.meta.generatedAt="bad";
            assert.equal(staleNotice(Date.parse("2026-12-31T01:23:00Z")),"");
            assert.equal(snapshotStatus(),"Snapshot generation time unknown");
        """)
