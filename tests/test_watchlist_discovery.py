"""Watchlist evidence uses exact URLs and preserves unresolved status."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class WatchlistDiscovery(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_frontier_watch_cannot_transfer_by_headline_prefix(self):
        self.check("""
            state.watchlist=[
              {item:"Distinctive prefix model release",category:"Frontier Watch",sourceUrl:"https://a.test/exact"},
              {item:"Other",category:"Momentum",sourceUrl:"https://a.test/other"},
              {item:"Malformed",category:"Frontier Watch",sourceUrl:"javascript:alert(1)"}
            ];
            assert.ok(isFrontier({headline:"Renamed release",sourceUrl:"https://a.test/exact"}));
            assert.ok(!isFrontier({headline:"Distinctive prefix another publisher",sourceUrl:"https://b.test/exact"}));
            assert.ok(!isFrontier({headline:"Other",sourceUrl:"https://a.test/other"}));
            assert.ok(!isFrontier({headline:"Malformed",sourceUrl:"javascript:alert(1)"}));
            assert.ok(isFrontier({summary:"A frontier model is mentioned"}));
        """)

    def test_exact_radar_relationship_is_not_asserted_as_confirmation(self):
        self.check("""
            const rows=[{id:"f1",sourceUrl:"https://a.test/story",headline:"Original title"}];
            state.findingsByUrl=indexFindings(rows);
            const matching={item:"Renamed watch",sourceUrl:"https://a.test/story",needs:"Check device requirements"};
            const markup=watchCard(matching);
            assert.match(markup,/data-finding="f1"/);
            assert.match(markup,/Also on Radar/);
            assert.match(markup,/Needs confirmation/);
            assert.match(markup,/Check device requirements/);
            assert.doesNotMatch(watchCard({item:"Original title",sourceUrl:"https://b.test/story"}),/Also on Radar/);
            assert.doesNotMatch(watchCard({item:"Bad",sourceUrl:"javascript:alert(1)"}),/href=|Also on Radar/);
        """)

    def test_watchlist_filters_counts_and_order(self):
        self.check("""
            const rows=[
              {id:"a",item:"Alpha model",category:"Frontier Watch",sourceUrl:"https://a.test/a",dateAdded:"2026-12-01"},
              {id:"b",item:"Alpha release",category:"Momentum",sourceUrl:"https://a.test/b",dateAdded:"2026-12-30",needs:"Check device"},
              {id:"c",item:"Beta model",category:"Confirmation Gap",sourceUrl:"https://a.test/c",dateAdded:"2026-12-25",needs:"Check device"},
              {id:"d",item:"Alpha model",category:"Confirmation Gap",sourceUrl:"https://a.test/d",dateAdded:"2026-12-26"}
            ];
            state.findingsByUrl=indexFindings([{id:"fa",sourceUrl:"https://a.test/a"},{id:"fb",sourceUrl:"https://a.test/b"}]);
            const out=selectWatchRows(rows,{query:"alpha",category:"Momentum",radar:"linked",sort:"newest"});
            assert.deepEqual(out.matches.map(x=>x.id),["b"]);
            assert.equal(out.categoryCounts.get("Frontier Watch"),1);
            assert.equal(out.categoryCounts.get("Momentum"),1);
            assert.equal(out.categoryCounts.get("Confirmation Gap")||0,0);
            assert.equal(out.categoryTotal,2);
            assert.equal(out.linkedCount,1);assert.equal(out.unlinkedCount,0);
            assert.deepEqual(selectWatchRows(rows,{query:"device",sort:"newest"}).matches.map(x=>x.id),["b","c"]);
            assert.deepEqual(selectWatchRows(rows,{radar:"unlinked"}).matches.map(x=>x.id),["d","c"]);
            assert.deepEqual(selectWatchRows(rows,{}).matches.map(x=>x.id),["a","b","d","c"]);
        """)

    def test_watch_card_surfaces_recorded_dates_without_inventing_status(self):
        self.check("""
            const markup=watchCard({item:"Model",dateAdded:"2026-12-15",lastReviewed:"2026-12-29",status:"Watching"});
            assert.match(markup,/Added/);assert.match(markup,/Last reviewed/);
            assert.match(markup,/2026-12-15/);assert.match(markup,/2026-12-29/);
            assert.match(markup,/Watching/);
            const unknown=watchCard({item:"Unknown",dateAdded:"bad",lastReviewed:""});
            assert.doesNotMatch(unknown,/datetime="bad"|Last reviewed|Confirmed/);
        """)
