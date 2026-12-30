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
