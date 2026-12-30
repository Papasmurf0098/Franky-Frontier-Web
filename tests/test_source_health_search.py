"""Source health lookup is separate from headline search and never hides overall health."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class SourceHealthSearch(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_search_combines_name_and_attention_without_changing_health_totals(self):
        self.check("""
            const rows=[
              {name:"Alpha News",status:"ok"},
              {name:"Alpha Models",status:"circuit_open"},
              {name:"Beta News",status:"not_modified"},
              {name:"Gamma",status:"not_checked"}
            ];
            assert.deepEqual(selectSourceHealth(rows," alpha ",false).map(x=>x.name),["Alpha Models","Alpha News"]);
            assert.deepEqual(selectSourceHealth(rows,"alpha",true).map(x=>x.name),["Alpha Models"]);
            assert.deepEqual(selectSourceHealth(rows,"news alpha",false).map(x=>x.name),["Alpha News"]);
            assert.deepEqual(selectSourceHealth(rows,"",true).map(x=>x.name),["Alpha Models","Gamma"]);
            assert.deepEqual(sourceHealthCounts(rows),{read:1,unchanged:1,attention:2});
        """)

    def test_exact_name_does_not_select_similarly_named_or_missing_sources(self):
        self.check("""
            const rows=[{name:"Alpha",status:"ok"},{name:"Alpha Blog",status:"ok"}];
            assert.deepEqual(selectSourceHealth(rows,"Alpha",false,true).map(x=>x.name),["Alpha"]);
            assert.deepEqual(selectSourceHealth(rows,"Old Alpha",false,true),[]);
            assert.deepEqual(selectSourceHealth(rows,"Alpha",true,true),[]);
        """)

    def test_detail_links_only_to_configured_exact_health_rows(self):
        self.check("""
            state.sources=[{name:'<img src=x> Alpha',status:"ok"},{name:"Alpha Blog",status:"ok"}];
            const markup=radarHealthAction({sourceName:'<img src=x> Alpha'});
            assert.match(markup,/data-source-health="&lt;img/);
            assert.match(markup,/Check source health/);
            assert.doesNotMatch(markup,/<img/);
            assert.equal(radarHealthAction({sourceName:"Alpha"}),"");
            assert.equal(radarHealthAction({company:"Alpha Blog"}),"");
        """)

    def test_clear_source_filters_preserves_order_scan_history_and_wire_state(self):
        self.check("""
          const controls=Object.fromEntries(["sourceHealthSearch","clearSourceHealthSearch","sourceEligibilityFilter","sourceFamilyFilter","sourceCoverageFilter","sourceOrder","allSources","sourceIssues"].map(id=>[id,{
            value:"active",hidden:false,pressed:id==="sourceIssues"?"true":"false",
            getAttribute(){return this.pressed},setAttribute(key,value){this.pressed=value}
          }]));
          document.getElementById=id=>controls[id];
          controls.sourceOrder.value="older";
          state.sourceHealthQuery="Exact name";state.sourceHealthExact=true;
          state.scanHistorySource="preserved";state.wireFull=true;state.toolQuery="other";
          assert.equal(hasSourceHealthFilters(),true);
          resetSourceHealthFilters();
          assert.equal(state.sourceHealthQuery,"");assert.equal(state.sourceHealthExact,false);
          for(const id of ["sourceHealthSearch","sourceEligibilityFilter","sourceFamilyFilter","sourceCoverageFilter"]) assert.equal(controls[id].value,"");
          assert.equal(controls.sourceIssues.pressed,"false");assert.equal(controls.allSources.pressed,"true");
          assert.equal(controls.sourceOrder.value,"older");
          assert.equal(state.scanHistorySource,"preserved");assert.equal(state.wireFull,true);assert.equal(state.toolQuery,"other");
          assert.equal(hasSourceHealthFilters(),false);
        """)

    def test_unchanged_source_results_do_not_repeat_live_region_updates(self):
        self.check("""
          let text="Showing 81 of 81 sources.",writes=0;
          const status={get textContent(){return text},set textContent(value){text=value;writes++}};
          document.getElementById=id=>status;
          setSourceResults("Showing 81 of 81 sources.");
          assert.equal(writes,0);
          setSourceResults("Showing 0 of 81 sources.");
          assert.equal(writes,1);
          setSourceResults("Showing 0 of 81 sources.");
          assert.equal(writes,1);
        """)
