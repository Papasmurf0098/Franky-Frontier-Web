"""Home shortcuts use existing exact filter combinations, not new rankings."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class HomeDiscovery(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_home_markup_uses_exact_existing_quick_views_and_watch_count(self):
        self.check("""
          const counts=new Map([["mac",11],["gguf",3],["ios",0],["automation",6],["openrouter",4]]);
          const markup=homeDiscoveryMarkup(counts,13);
          for(const preset of RADAR_QUICK_VIEWS){
            assert.match(markup,new RegExp('data-quick-view="'+preset.id+'"'));
            assert.ok(markup.includes(String(counts.get(preset.id))+" finding"+(counts.get(preset.id)===1?"":"s")));
          }
          assert.match(markup,/data-home-watch-review/);
          assert.match(markup,/13 watch leads/);
          assert.equal((markup.match(/data-quick-view=/g)||[]).length,5);
          assert.match(homeDiscoveryMarkup(new Map(),0),/0 watch leads/);
        """)

    def test_cached_counts_do_not_change_current_radar_or_watch_filters(self):
        self.check("""
          state.asOf=Date.parse("2026-12-30T18:00:00Z");
          state.findings=[{id:"m",headline:"MLX local model",date:"2026-12-29",access:"Laptop | Code"},
              {id:"p",headline:"iPhone app",date:"2026-12-29",access:"Phone | No-code"}];
          state.filters={...RADAR_DEFAULT_FILTERS,search:"unrelated",priority:"High"};
          state.watchFilters={...WATCH_DEFAULT_FILTERS,priority:"Low",query:"current"};
          const before=JSON.stringify({r:state.filters,w:state.watchFilters});
          const a=cachedQuickViewCounts(),b=cachedQuickViewCounts();
          assert.equal(a,b);
          assert.equal(a.get("mac"),1);assert.equal(a.get("ios"),1);
          assert.equal(JSON.stringify({r:state.filters,w:state.watchFilters}),before);
          state.findings=[...state.findings,{id:"z",headline:"MLX new",date:"2026-12-29",access:"Laptop | Code"}];
          assert.equal(cachedQuickViewCounts().get("mac"),2);
        """)
