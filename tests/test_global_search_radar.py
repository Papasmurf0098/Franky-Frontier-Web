"""Wire search exposes broader Radar matches without silently removing filters."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class GlobalSearchRadar(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_counts_distinguish_current_radar_view_and_all_matching_findings(self):
        self.check("""
            const rows=[
              {id:"a",headline:"Useful agent",priority:"High",access:"Phone | No-code"},
              {id:"b",headline:"Useful agent",priority:"Low",access:"Laptop | Code"},
              {id:"c",headline:"Unrelated",priority:"High",access:"Phone | No-code"}
            ];
            Object.assign(state.filters,{search:"useful agent",priority:"High",access:"Phone"});
            const before=JSON.stringify(state.filters);
            assert.deepEqual(wireRadarMatchCounts(rows,""),{total:2,filtered:1});
            assert.equal(JSON.stringify(state.filters),before);
            state.filters.priority="Medium";
            assert.deepEqual(wireRadarMatchCounts(rows,""),{total:2,filtered:0});
            state.filters.search="";
            assert.deepEqual(wireRadarMatchCounts(rows,""),{total:0,filtered:0});
        """)

    def test_links_make_narrowing_explicit_even_when_current_view_has_zero_matches(self):
        self.check("""
            assert.deepEqual(radarSearchLinkLabels({total:5,filtered:2}),
              {current:"2 with Radar filters",broader:"5 across all Radar findings",empty:""});
            assert.deepEqual(radarSearchLinkLabels({total:5,filtered:0}),
              {current:"",broader:"5 across all Radar findings",empty:"0 with Radar filters"});
            assert.deepEqual(radarSearchLinkLabels({total:5,filtered:5}),
              {current:"5 on the radar",broader:"",empty:""});
            assert.deepEqual(radarSearchLinkLabels({total:0,filtered:0}),{current:"",broader:"",empty:""});
        """)
