"""Watch follow-up checklist and exact saved-record navigation."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class WatchChecklist(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_followup_selection_bounded_with_saved_review_and_context(self):
        self.check(r"""
          state.asOf=Date.parse("2026-12-30T17:00:00Z");
          state.meta.generatedAt="2026-12-30T06:54:47Z";
          state.watchFilters={...WATCH_DEFAULT_FILTERS,query:"private query",priority:"High",review:"older",sort:"oldest-review"};
          const base={category:"Momentum",priority:"High",dateAdded:"2026-11-01",lastReviewed:"2026-11-02",sourceLead:"Publisher",status:"private query",needs:"Check local model terms",why:"Seen more than once"};
          state.watchlist=Array.from({length:12},(_,i)=>({...base,id:"w"+i,item:"Lead "+i,sourceUrl:"https://x.test/"+i}));
          state.watchlist.push({...base,id:"excluded",item:"Low priority",priority:"Low",sourceUrl:"https://x.test/low"});
          state.watchlist[1].sourceUrl="https://user:pass@example.test/secret";
          state.watchlist[2].needs="<script>bad</script>\u0000";
          state.findingsByUrl=new Map([[state.watchlist[0].sourceUrl,{id:"f"}]]);
          state.headlines=[{url:state.watchlist[0].sourceUrl,sourceName:"Publisher"}];
          const out=buildWatchChecklist();
          assert.equal(out.count,10);assert.equal(out.total,12);
          assert.match(out.text,/First 10 of 12 matching/);
          assert.match(out.text,/Saved watch priority: High/);
          assert.match(out.text,/Needs confirmation: Check local model terms/);
          assert.match(out.text,/Last scanner review: 2026-11-02/);
          assert.match(out.text,/Same recorded Radar URL/);
          assert.match(out.text,/Matching Wire headline/);
          assert.match(out.text,/Archive or identity unknown/);
          assert.match(out.text,/Search applied \(query omitted\)/);
          assert.doesNotMatch(out.text,/private query|user:pass|<script>|\u0000|Low priority|Lead 10/);
          assert.match(out.text,/not verified|not confirmation/i);
          state.watchScope="all";state.wireAll=state.headlines;
          assert.match(buildWatchChecklist().text,/No exact match in retained Wire/);
          state.watchFilters.priority="Medium";
          assert.deepEqual(buildWatchChecklist(),{count:0,total:0,text:""});
        """)

    def test_exact_links_from_matching_context_are_scoped_not_guessed(self):
        self.check(r"""
          const url="https://x.test/a?x=1";
          const row={id:"w",sourceUrl:url,sourceLead:"P",item:"Watch"};
          state.watchlist=[row];state.watchByUrl=indexWatchlist(state.watchlist);
          state.watchScope="latest";
          const href=watchListLink(url);
          assert.deepEqual(parseViewHash(href).shared,{query:url,scope:"latest"});
          assert.match(watchContextMarkup({sourceUrl:url}),/data-watch-list/);
          assert.match(watchDetailMarkup(row),/data-watch-list/);
          assert.equal(watchListLink("https://x.test/a"),"");
          assert.equal(watchListLink("javascript:alert(1)"),"");
          assert.equal(watchListLink("https://user:pass@example.test/x"),"");
          state.watchScope="all";assert.equal(parseViewHash(watchListLink(url)).shared.scope,"all");
          assert.deepEqual(watchRecordValues(url),{query:url,scope:"all",expanded:""});
        """)

    def test_quick_review_is_explicit_saved_priority_and_older_review(self):
        self.check(r"""
          state.asOf=Date.parse("2026-12-30T12:00:00Z");
          state.watchFilters={...WATCH_DEFAULT_FILTERS,query:"something else",category:"Frontier Watch"};
          const rows=[{id:"a",priority:"High",lastReviewed:"2026-11-01"},{id:"b",priority:"High",lastReviewed:"2026-12-29"},{id:"c",priority:"Low",lastReviewed:"2026-11-01"},{id:"d",priority:"High",lastReviewed:""}];
          assert.deepEqual(watchReviewShortcutFilters(),{...WATCH_DEFAULT_FILTERS,priority:"High",review:"older",sort:"oldest-review"});
          assert.equal(watchReviewShortcutCount(rows),1);
          assert.equal(state.watchFilters.query,"something else");
        """)
