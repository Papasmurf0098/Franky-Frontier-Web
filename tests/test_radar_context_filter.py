"""Exact contextual article classes can be browsed or excluded without rescoring."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class RadarContextFilter(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_context_counts_follow_other_filters_and_other_facets_follow_context(self):
        self.check("""
          const rows=[
            {id:"story",sourceName:"OpenAI News",sourceUrl:"https://openai.com/business/customer-stories/example",priority:"High",status:"New",category:"Tools"},
            {id:"talk",sourceName:"Hacker News: AI",sourceUrl:"https://news.ycombinator.com/item?id=1",headline:"Ask HN: How do you use AI?",priority:"High",status:"New",category:"Tools"},
            {id:"release",sourceName:"OpenAI News",sourceUrl:"https://openai.com/index/release",priority:"High",status:"New",category:"Tools"},
            {id:"other",sourceName:"Other",sourceUrl:"https://openai.com/business/customer-stories/example",priority:"High",status:"New",category:"Tools"},
            {id:"older",sourceName:"OpenAI News",sourceUrl:"https://openai.com/business/customer-stories/old",priority:"Medium",status:"New",category:"Tools"}
          ];
          state.findings=rows;state.filters={...RADAR_DEFAULT_FILTERS,view:"high",context:"other"};
          const selected=selectRadarRows(rows,"");
          assert.deepEqual(selected.matches.map(x=>x.id),["release","other"]);
          assert.equal(selected.contextTotal,4);
          assert.deepEqual([...selected.contextCounts],[["customer-story",1],["ask-hn",1],["webinar",0],["other",2]]);
          assert.equal(selected.sourceCounts.get("OpenAI News"),1);
          assert.equal(selected.sourceCounts.get("Hacker News: AI")||0,0);
          assert.deepEqual(rows.filter(row=>matchesFilters(row,"")).map(x=>x.id),["release","other"]);
          state.filters.source="OpenAI News";state.filters.context="ask-hn";
          const zero=selectRadarRows(rows,"");
          assert.equal(zero.matches.length,0);assert.equal(zero.contextTotal,2);
          assert.match(radarRecoveryActions(zero,rows,""),/Clear recorded context \\(2\\)/);
          assert.deepEqual(rows.map(x=>x.priority),["High","High","High","High","Medium"]);
        """)

    def test_context_share_and_active_facet_are_explicit_and_strict(self):
        self.check("""
          assert.equal(RADAR_DEFAULT_FILTERS.context,"");
          state.filters={...RADAR_DEFAULT_FILTERS,context:"customer-story"};
          assert.ok(isFilteringRadar());
          assert.deepEqual(activeRadarFacets(),[{key:"context",label:"Context: Publisher customer stories"}]);
          const href=makeSharedFragment("radar",{view:"high",context:"other",search:"Model"});
          assert.deepEqual(parseViewHash(href).shared,{view:"high",context:"other",search:"Model"});
          assert.equal(parseViewHash("#radar?v=1&context=verified").invalidView,true);
          assert.equal(parseViewHash("#wire?v=1&context=other").invalidView,true);
        """)
