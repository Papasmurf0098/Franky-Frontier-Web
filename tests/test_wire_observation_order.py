"""Later-observation order is opt-in and never changes source-event chronology."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class WireObservationOrder(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_explicit_order_sorts_by_later_time_without_mutating_original_pool(self):
        self.check("""
            const rows=normalizeHeadlines([
              {url:"https://a.test/newer-event",headline:"Newer event",desk:"Industry",published_at:"2026-11-03T09:00:00Z",captured_at:"2026-11-03T10:00:00Z",later_observed_at:"2026-11-03T11:00:00Z"},
              {url:"https://b.test/earlier-event",headline:"Earlier event",desk:"Industry",published_at:"2026-11-02T09:00:00Z",captured_at:"2026-11-02T10:00:00Z",later_observed_at:"2026-11-04T11:00:00Z"},
              {url:"https://c.test/tie",headline:"Tie",desk:"Research",published_at:"2026-11-01T09:00:00Z",captured_at:"2026-11-01T10:00:00Z",later_observed_at:"2026-11-04T11:00:00Z"}
            ],3,"2026-11-04T12:00:00Z");
            const before=JSON.stringify(rows);
            assert.equal(wireDisplayRows(rows,false),rows);
            assert.deepEqual(wireDisplayRows(rows,true).map(x=>x.url),[rows[1].url,rows[2].url,rows[0].url]);
            assert.equal(JSON.stringify(rows),before);
            const first=timelineStamp(rows[1]);
            const later=timelineStamp(rows[1],true);
            assert.notEqual(first.date,later.date);
            assert.match(later.date,/^Observations:/);assert.match(later.label,/^Observed again/);
            assert.equal(rows[1].when,Date.parse("2026-11-02T09:00:00Z"));
        """)

    def test_ordered_shared_view_requires_observation_filter(self):
        self.check("""
            const filters={observed:"1",observationOrder:"latest",scored:"1"};
            assert.deepEqual(parseViewHash(makeSharedFragment("timeline",filters)).shared,filters);
            assert.equal(parseViewHash("#wire?v=1&observationOrder=latest").invalidView,true);
            assert.equal(parseViewHash("#wire?v=1&observed=1&observationOrder=unknown").invalidView,true);
            assert.equal(parseViewHash("#wire?v=1&observed=1").shared.observationOrder,undefined);
        """)
