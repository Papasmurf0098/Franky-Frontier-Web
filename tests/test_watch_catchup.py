"""Watchlist catch-up uses immutable first-added scan identity, not review dates."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class WatchCatchup(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_and_since_use_valid_numeric_runs_and_other_facets(self):
        self.check("""
          const base="FF-2026-12-29-234850",before=base+"-9",cut=base+"-10",after=base+"-11",next="FF-2026-12-30-171136";
          const rows=[
            {id:"old",runId:before,lastReviewed:"2026-12-30",priority:"High"},
            {id:"cut",runId:cut,lastReviewed:"2026-12-30",priority:"High"},
            {id:"new",runId:after,dateAdded:"2026-12-29",lastReviewed:"2026-12-29",priority:"High"},
            {id:"next",runId:next,dateAdded:"2026-12-30",lastReviewed:"2026-12-30",priority:"Low"},
            {id:"unknown",runId:"",lastReviewed:"2026-12-30",priority:"High"},
            {id:"bad",runId:"FF-2026-02-30-010000",lastReviewed:"2026-12-30",priority:"High"}
          ];
          assert.deepEqual(watchRunCounts(rows,cut),{exact:1,after:2,unknown:2});
          assert.deepEqual(selectWatchRows(rows,{...WATCH_DEFAULT_FILTERS,runId:cut}).matches.map(x=>x.id),["cut"]);
          assert.deepEqual(selectWatchRows(rows,{...WATCH_DEFAULT_FILTERS,sinceRun:cut,priority:"High"}).matches.map(x=>x.id),["new"]);
          assert.deepEqual(selectWatchRows(rows,{...WATCH_DEFAULT_FILTERS,sinceRun:cut}).matches.map(x=>x.id),["next","new"]);
          assert.equal(selectWatchRows(rows,{...WATCH_DEFAULT_FILTERS,sinceRun:"FF-2026-02-30-010000"}).matches.length,0);
          assert.equal(selectWatchRows(rows,{...WATCH_DEFAULT_FILTERS,runId:cut,sinceRun:cut}).matches.length,0);
          state.watchlist=rows;state.scanHistory=[];
          assert.match(watchRunNote("",cut),/first added after.*not review/i);
          assert.match(watchRunNote("",cut),/2.*invalid or missing/i);
          assert.match(watchRunNote("",cut),/not listed/i);
        """)

    def test_share_scope_is_strict_and_exact_history_buttons_use_retained_records(self):
        self.check("""
          const cut="FF-2026-12-22-192925",after="FF-2026-12-30-171136";
          assert.deepEqual(parseViewHash(makeSharedFragment("watchlist",{sinceRun:cut,priority:"High",scope:"latest"})).shared,{sinceRun:cut,priority:"High",scope:"latest"});
          assert.equal(parseViewHash("#watchlist?v=1&sinceRun="+cut+"&runId="+cut).invalidView,true);
          assert.equal(parseViewHash("#watchlist?v=1&runId=FF-2026-02-30-000000").invalidView,true);
          state.watchlist=[{id:"one",runId:cut},{id:"two",runId:after},{id:"three",runId:after}];
          state.findings=[{id:"f",runId:cut}];state.scanHistory=[{runId:cut,watch:99,retainedRadar:1,coverage:null,attention:{},status:"completed"}];
          state.meta.latestRunId=cut;
          const html=scanHistoryCard(state.scanHistory[0]);
          assert.match(html,/data-history-watch/);
          assert.match(html,/1 retained watch item first added in this scan/i);
          assert.match(html,/2 retained watch items first added after/i);
          assert.match(html,/sinceRun=FF-2026-12-22-192925/);
          const live=latestSavedFollowupMarkup();
          assert.match(live,/data-history-radar/);
          assert.match(live,/data-history-watch/);
          assert.match(live,/1 retained Radar finding/);
          assert.match(live,/1 retained Watchlist item/);
          state.scanHistory=null;assert.equal(latestSavedFollowupMarkup(),"");
        """)

    def test_newest_added_uses_first_added_scan_to_order_same_day_ties(self):
        self.check("""
          const base="FF-2026-12-22-192925",dateAdded="2026-12-22";
          const rows=[
            {id:"older",runId:"FF-2026-12-22-024559",dateAdded,lastReviewed:"2026-12-30"},
            {id:"unknown",runId:"bad",dateAdded},
            {id:"nine",runId:base+"-9",dateAdded},
            {id:"ten",runId:base+"-10",dateAdded},
            {id:"missing",dateAdded},
            {id:"tomorrow",runId:"FF-2026-12-23-000001",dateAdded:"2026-12-23"}
          ];
          assert.deepEqual(selectWatchRows(rows,{...WATCH_DEFAULT_FILTERS,sort:"newest"}).matches.map(x=>x.id),
            ["tomorrow","ten","nine","older","unknown","missing"]);
          assert.deepEqual(selectWatchRows(rows,{...WATCH_DEFAULT_FILTERS,sort:"newest",sinceRun:base}).matches.map(x=>x.id),
            ["tomorrow","ten","nine"]);
          state.watchlist=rows;state.findings=[];state.scanHistory=[{runId:base,watch:0,coverage:null,attention:{}}];
          const html=scanHistoryCard(state.scanHistory[0]);
          assert.match(html,/data-history-watch-since href="[^"]*sort=newest/);
        """)
