"""Compact active facets expose only hidden controls and can be removed independently."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class ActiveFilters(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_labels_cover_active_hidden_facets_without_duplicating_tabs_or_search(self):
        self.check("""
            Object.assign(state.filters,{view:"high",search:"local",priority:"Medium",access:"Laptop",
               barrier:"Low-code",category:"Local Models",mention:"gguf",period:"30",
               repeat:"repeat",runId:"FF-2026-12-30-064508"});
            const labels=activeRadarFacets();
            assert.deepEqual(labels.map(x=>x.key),["priority","access","barrier","category","mention","period","repeat","runId"]);
            assert.ok(labels.some(x=>x.key==="mention"&&x.label==="Mentions: GGUF"));
            assert.ok(labels.some(x=>x.key==="period"&&x.label==="Last 30 days"));
            assert.ok(labels.some(x=>x.key==="runId"&&x.label.includes("FF-2026-12-30-064508")));
            state.filters.mention="any";
            assert.ok(activeRadarFacets().some(x=>x.label==="Any source mention"));
        """)

    def test_clear_one_facet_does_not_reset_other_controls(self):
        self.check("""
            Object.assign(state.filters,{view:"local",search:"agent",access:"Laptop",category:"Old",mention:"gguf",period:"7"});
            state.sharedSelection={category:"Old"};
            els.categoryFilter={value:"Old"};
            let renders=0;renderFilteredViews=()=>{renders++};
            assert.ok(clearRadarFacet("category"));
            assert.equal(els.categoryFilter.value,"");
            assert.equal(state.filters.category,"");
            assert.equal(state.sharedSelection.category,undefined);
            assert.equal(state.filters.view,"local");
            assert.equal(state.filters.search,"agent");
            assert.equal(state.filters.access,"Laptop");
            assert.equal(state.filters.mention,"gguf");
            assert.equal(state.filters.period,"7");
            assert.equal(renders,1);
            assert.equal(clearRadarFacet("search"),false);
            assert.equal(clearRadarFacet("constructor"),false);
            assert.equal(renders,1);
        """)

    def test_user_controlled_labels_are_escaped_and_no_code_is_run(self):
        self.check("""
            state.filters.category='<img src=x onerror=alert(1)>';
            const markup=activeFacetMarkup();
            assert.ok(markup.includes('data-remove-facet="category"'));
            assert.ok(markup.includes('&lt;img'));
            assert.doesNotMatch(markup,/<img/);
            assert.ok(markup.includes('aria-label="Remove category:'));
        """)
