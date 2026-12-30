"""Optional home-use order is a saved heuristic, never inferred fit or default rank."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class HomeUseSort(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_valid_recorded_component_and_deterministic_ties(self):
        self.check(r"""
          const row=(id,solo,date,priority="High")=>({id,headline:id,date,priority,score:30,breakdown:{solo}});
          const rows=[row("unknown",null,"2026-12-30"),row("mid",3,"2026-12-30"),row("older",5,"2026-12-20"),row("newer",5,"2026-12-29"),row("low",0,"2026-12-30"),row("bad",6,"2026-12-30")];
          for(const bad of [null,undefined,"5",-1,6,NaN,Infinity,4.5,true]) assert.equal(recordedHomeScore({breakdown:{solo:bad}}),null);
          assert.equal(recordedHomeScore(rows[4]),0);
          assert.equal(recordedHomeScore({}),null);
          assert.deepEqual([...rows].sort(byHomeUse).map(x=>x.id),["newer","older","mid","low","unknown","bad"]);
          assert.deepEqual([...rows].sort(radarSorter("top")).map(x=>x.id),[...rows].sort(byTop).map(x=>x.id));
          state.sort="home";
          assert.deepEqual([...groupFindings([...rows].sort(byHomeUse)).keys()],["Recorded home-use 4–5/5","Recorded home-use 3/5","Recorded home-use 0–2/5","Home-use score unavailable"]);
        """)

    def test_component_facet_respects_all_other_prospective_counts(self):
        self.check(r"""
          const row=(id,source,solo,access)=>({id,headline:id,sourceName:source,priority:"High",status:"New",access,breakdown:{solo}});
          const rows=[row("a","P",5,"Laptop | Code"),row("b","P",3,"Laptop | Code"),row("c","Q",4,"Laptop | Code"),row("d","P",4,"Phone | No-code"),row("e","P",null,"Laptop | Code")];
          state.filters={...RADAR_DEFAULT_FILTERS,source:"P",access:"Laptop",homeScore:"strong"};
          const result=selectRadarRows(rows,"");
          assert.deepEqual(result.matches.map(x=>x.id),["a"]);
          assert.equal(result.homeScoreTotal,3);
          assert.equal(result.homeScoreCounts.get("strong"),1);
          assert.equal(result.homeScoreCounts.get("mid"),1);
          assert.equal(result.homeScoreCounts.get("unknown"),1);
          assert.equal(result.sourceCounts.get("Q"),1);
          assert.equal(result.sourceTotal,2);
          assert.equal(result.statusTotal,1);
          assert.equal(result.watchUnlinked,1);
          assert.deepEqual(rows.filter(x=>matchesFilters(x,"")).map(x=>x.id),["a"]);
          state.filters.homeScore="unknown";
          assert.deepEqual(selectRadarRows(rows,"").matches.map(x=>x.id),["e"]);
        """)

    def test_shared_order_filter_and_shortlist_and_comparison(self):
        self.check(r"""
          state.findings=[
            {id:"a",headline:"Alpha",priority:"High",score:30,breakdown:{solo:3},sourceUrl:"https://x.test/a",sourceName:"P",date:"2026-12-30"},
            {id:"b",headline:"Beta",priority:"Low",score:18,breakdown:{solo:5},sourceUrl:"https://x.test/b",sourceName:"P",date:"2026-12-20"}
          ];
          state.sort="home";
          state.filters={...RADAR_DEFAULT_FILTERS};
          const shared=parseViewHash(makeSharedFragment("radar",{sort:"home",homeScore:"strong"})).shared;
          assert.equal(shared.sort,"home");assert.equal(shared.homeScore,"strong");
          assert.ok(parseViewHash("#radar?v=1&homeScore=all").invalidView);
          const out=buildRadarShortlist();
          assert.ok(out.text.indexOf("Beta")<out.text.indexOf("Alpha"));
          assert.match(out.text,/Recorded at-home usefulness first/);
          assert.match(out.text,/Recorded home-use score: 5\/5/);
          const explicit=buildRadarShortlist(state.findings);
          assert.ok(explicit.text.indexOf("Alpha")<explicit.text.indexOf("Beta"));
          assert.match(explicit.text,/selection order/);
          assert.match(compareCard(state.findings[1]),/Home-use component/);
        """)
