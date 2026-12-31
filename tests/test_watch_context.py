"""Watch evidence is discoverable from exact Wire and Radar URLs."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class WatchContext(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_wire_watch_button_preserves_score_precedence_and_exact_identity(self):
        self.check(r"""
            const rows=[
              {id:"w1",item:"Repeated title",sourceUrl:"https://a.test/watch"},
              {id:"w2",item:"Score and watch",sourceUrl:"https://a.test/scored"},
              {id:"bad",item:"Bad",sourceUrl:"javascript:alert(1)"},
              {id:"w3",item:"Second observation",sourceUrl:"https://a.test/watch"}
            ];
            state.watchByUrl=indexWatchlist(rows);
            state.findingsByUrl=indexFindings([{id:"f1",sourceUrl:"https://a.test/scored",score:4.2}]);
            assert.equal(state.watchByUrl.size,2);
            assert.equal(state.watchByUrl.get("https://a.test/watch").length,2);
            assert.match(wireScore({url:"https://a.test/watch"}),/data-watch-detail="w1"/);
            assert.match(wireScore({url:"https://a.test/watch"}),/Watchlist/);
            assert.match(wireScore({url:"https://a.test/scored"}),/data-finding="f1"/);
            assert.doesNotMatch(wireScore({url:"https://a.test/scored"}),/data-watch-detail/);
            assert.equal(wireScore({url:"https://b.test/watch",headline:"Repeated title"}),"");
            assert.equal(wireScore({url:"javascript:alert(1)"}),"");
        """)

    def test_radar_context_shows_all_exact_records_and_preserves_uncertainty(self):
        self.check(r"""
            const row={id:"w1",item:"<img src=x>",sourceUrl:"https://a.test/watch",category:"Momentum",status:"Watching",dateAdded:"2026-12-20",lastReviewed:"2026-12-29",why:"<script>bad</script>",needs:"Check device"};
            const other={id:"w2",item:"Second observation",sourceUrl:row.sourceUrl,needs:"Check date"};
            state.watchByUrl=indexWatchlist([row,other]);
            const markup=watchContextMarkup({sourceUrl:row.sourceUrl});
            assert.match(markup,/Watchlist context \(2\)/);
            assert.match(markup,/same recorded source URL/i);
            assert.match(markup,/not confirmation/i);
            assert.match(markup,/Needs confirmation/);
            assert.match(markup,/Check device/);
            assert.match(markup,/Check date/);
            assert.match(markup,/2026-12-29/);
            assert.match(markup,/Watching/);
            assert.match(markup,/Momentum reflects title similarity/);
            assert.match(markup,/&lt;script&gt;/);
            assert.doesNotMatch(markup,/<script|<img|data-finding/);
            assert.equal(watchContextMarkup({sourceUrl:"https://b.test/watch",headline:row.item}),"");
        """)

    def test_watch_dialog_reuses_original_evidence_and_safe_links(self):
        self.check(r"""
            const normal={id:"w",item:"<b>watch</b>",sourceUrl:"https://a.test/story",sourceLead:"Original publisher",needs:"Confirm actual release"};
            state.watchByUrl=indexWatchlist([normal]);
            state.findingsByUrl=indexFindings([{id:"f",sourceUrl:normal.sourceUrl,score:4}]);
            const html=watchDetailMarkup(normal);
            assert.ok(html.includes("&lt;b&gt;watch&lt;/b&gt;"));
            assert.match(html,/href="https:\/\/a.test\/story"/);
            assert.match(html,/data-finding="f"/);
            assert.match(html,/Confirm actual release/);
            assert.match(html,/not confirmation/i);
            assert.doesNotMatch(watchDetailMarkup({id:"bad",item:"Bad",sourceUrl:"javascript:alert(1)"}),/href=|data-finding=/);
        """)


    def test_wire_watch_facet_counts_and_intersection(self):
        self.check(r"""
            const rows=normalizeHeadlines([
              {url:"https://x.test/both",headline:"Local model",source_name:"A",desk:"Industry"},
              {url:"https://x.test/watch",headline:"Local model",source_name:"A",desk:"Industry"},
              {url:"https://x.test/radar",headline:"Local model",source_name:"B",desk:"Industry"},
              {url:"https://x.test/no",headline:"Local model",source_name:"B",desk:"Industry"},
              {url:"https://x.test/other",headline:"Cloud model",source_name:"B",desk:"Industry"}
            ]);
            state.findingsByUrl=indexFindings([{sourceUrl:rows[0].url},{sourceUrl:rows[2].url}]);
            state.watchByUrl=indexWatchlist([{sourceUrl:rows[0].url},{sourceUrl:rows[1].url},{sourceUrl:rows[4].url}]);
            state.filters.search="local";
            const opts={source:"",desk:"Industry",range:null,onlyScored:false,onlyWatched:false};
            const all=selectWireRows(rows,opts);
            assert.equal(all.pool.length,4);
            assert.equal(all.scoredCount,2);assert.equal(all.watchedCount,2);
            const watched=selectWireRows(rows,{...opts,onlyWatched:true});
            assert.deepEqual(watched.pool.map(x=>x.url),[rows[0].url,rows[1].url]);
            assert.equal(watched.scoredCount,1);assert.equal(watched.watchedCount,2);
            assert.deepEqual(Array.from(watched.sourceCounts).sort(),[["A",2],["B",0]]);
            const both=selectWireRows(rows,{...opts,onlyWatched:true,onlyScored:true});
            assert.deepEqual(both.pool.map(x=>x.url),[rows[0].url]);
            assert.equal(both.scoredCount,1);assert.equal(both.watchedCount,1);
            const other=selectWireRows(rows,{...opts,source:"B",onlyScored:true});
            assert.equal(other.watchedCount,0);assert.equal(other.scoredCount,1);
            assert.equal(other.pool.length,1);
        """)

    def test_shared_watch_filter_is_explicit_and_preserves_older_views(self):
        self.check(r"""
            const values={period:"7",source:"Example",watched:"1",scored:"1"};
            assert.deepEqual(parseViewHash(makeSharedFragment("timeline",values)).shared,values);
            assert.equal(parseViewHash("#wire?v=1&scored=1").shared.watched,undefined);
            assert.equal(parseViewHash("#wire?v=1&watched=0").invalidView,true);
            assert.equal(parseViewHash("#radar?v=1&watched=1").invalidView,true);
        """)
