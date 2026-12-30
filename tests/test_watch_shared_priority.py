"""Watchlist shared triage views preserve scope and exact recorded priority."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class WatchSharedPriority(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_watch_fragment_strict_and_separate_from_radar(self):
        self.check("""
          const values={query:"https://x.test/a?b=1&c=2",category:"Confirmation Gap",priority:"High",radar:"unlinked",wire:"unknown",review:"older",sort:"oldest-review",scope:"latest",expanded:"1"};
          const parsed=parseViewHash(makeSharedFragment("watchlist",values));
          assert.deepEqual(parsed,{page:"radar",anchor:"watchlist",sharePage:"watchlist",shared:values});
          assert.deepEqual(parseViewHash("#watchlist"),{page:"radar",anchor:"watchlist"});
          const longer="https://x.test/"+ "x".repeat(400);
          assert.equal(parseViewHash(makeSharedFragment("watchlist",{query:longer,scope:"all"})).shared.query,longer);
          for (const h of ["#watchlist?v=2","#watchlist?v=1&priority=Bad","#watchlist?v=1&query=%00","#watchlist?v=1&query="+ "x".repeat(257),
            "#watchlist?v=1&scope=bad","#watchlist?v=1&wire=other","#watchlist?v=1&review=late","#watchlist?v=1&sort=top","#watchlist?v=1&scope=all&scope=latest",
            "#watchlist?v=1&search=some","#watchlist?v=1&runId=FF-2026-12-30-000000","#watchlist?v=1&expanded=0"]) {
            assert.equal(parseViewHash(h).invalidView,true,h);
            assert.equal(parseViewHash(h).shared,undefined,h);
          }
          assert.equal(parseViewHash("#radar?v=1&query=watch").invalidView,true);
        """)

    def test_scope_switch_does_not_discard_wire_archive_or_infer_unlinked(self):
        self.check("""
          const a={sourceUrl:"https://x.test/a",sourceLead:"P"}, b={sourceUrl:"https://x.test/b",sourceLead:"P"},c={sourceUrl:"https://x.test/c",sourceLead:"P"};
          state.headlines=[{url:a.sourceUrl,sourceName:"P"}];
          state.wireAll=[...state.headlines,{url:b.sourceUrl,sourceName:"P"}];
          state.wireFull=true;
          assert.equal(watchUsesFullWire(),true);
          assert.equal(watchWireState(b).group,"linked");
          state.watchScope="latest";
          assert.equal(watchUsesFullWire(),false);
          assert.equal(watchWireState(a).group,"linked");
          assert.equal(watchWireState(b).group,"unknown");
          assert.equal(watchWireState(c).group,"unknown");
          assert.equal(state.wireFull,true);
          assert.equal(state.wireAll.length,2);
          assert.equal(currentSharedValues("watchlist").scope,"latest");
          state.watchScope="all";
          assert.equal(watchWireState(b).group,"linked");
          assert.equal(watchWireState(c).group,"unlinked");
          assert.equal(currentSharedValues("watchlist").scope,"all");
          state.wireAll=null;
          assert.equal(watchWireState(c).group,"unknown");
          assert.equal(currentSharedValues("watchlist").scope,"all");
        """)

    def test_recorded_watch_priority_is_orthogonal_and_counts_prospective(self):
        self.check("""
          state.asOf=Date.parse("2026-12-30T12:00:00Z");
          const base={sourceLead:"P",category:"Momentum",lastReviewed:"2026-11-01"};
          const rows=[
            {...base,id:"a",sourceUrl:"https://x.test/a",priority:"High"},
            {...base,id:"b",sourceUrl:"https://x.test/b",priority:"Low"},
            {...base,id:"c",sourceUrl:"https://x.test/c",priority:"High",lastReviewed:"2026-12-29"},
            {...base,id:"d",sourceUrl:"https://x.test/d",priority:"unknown"},
            {...base,id:"e",sourceUrl:"https://x.test/e",priority:"High",category:"Frontier Watch"}
          ];
          const filters={...WATCH_DEFAULT_FILTERS,priority:"High",review:"older",category:"Momentum"};
          const selection=selectWatchRows(rows,filters);
          assert.deepEqual(selection.matches.map(x=>x.id),["a"]);
          assert.equal(selection.priorityCounts.get("High"),1);
          assert.equal(selection.priorityCounts.get("Low"),1);
          assert.equal(selection.priorityCounts.get("unknown"),1);
          assert.equal(selection.categoryCounts.get("Frontier Watch"),1);
          assert.equal(selection.reviewCounts.get("recent"),1);
          assert.deepEqual(selectWatchRows(rows,{...filters,priority:"unknown"}).matches.map(x=>x.id),["d"]);
          assert.match(watchCard(rows[0]),/Saved watch priority: High/);
        """)
