"""Practical quick views are exact, explicit filter presets without persistence."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class RadarQuickViews(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_preset_filters_are_complete_fresh_and_shareable(self):
        self.check("""
            Object.assign(state.filters,{view:"high",source:"Prior",family:"Prior family",tier:"Tier 1",search:"private query",period:"7",watch:"linked",license:"tag:mit",gate:"gated",homeScore:"strong",context:"customer-story",guide:"id:ollama"});
            const filters=quickViewFilters("mac");
            assert.deepEqual(filters,{view:"all",runId:"",sinceRun:"",sinceGroup:"",priority:"",status:"",access:"Laptop",barrier:"",
              category:"",mention:"apple",task:"",guide:"",source:"",family:"",tier:"",period:"30",repeat:"",watch:"",license:"",gate:"",homeScore:"",context:"",search:""});
            filters.access="Phone";
            assert.equal(quickViewFilters("mac").access,"Laptop");
            assert.equal(quickViewFilters("constructor"),null);
            assert.equal(state.filters.search,"private query");
            for(const preset of RADAR_QUICK_VIEWS){
                const values=quickViewFilters(preset.id);
                const nonempty=Object.fromEntries(Object.entries(values).filter(([k,v])=>v));
                assert.deepEqual(parseViewHash(makeSharedFragment("radar",values)).shared,nonempty);
            }
        """)

    def test_counts_ignore_current_controls_and_match_manual_filters_exactly(self):
        self.check("""
            state.asOf=Date.parse("2026-12-30T12:00:00Z");
            const rows=[
              {id:"a",date:"2026-12-30",headline:"MLX model",access:"Laptop | Code"},
              {id:"b",date:"2026-12-29",headline:"GGUF model",access:"Both | Low-code"},
              {id:"c",date:"2026-12-29",headline:"iOS app",access:"Phone | No-code"},
              {id:"d",date:"2026-12-29",headline:"Automation",access:"Both | No-code",category:"Automation / Workflow Updates"},
              {id:"e",date:"2026-12-29",headline:"Model",sourceName:"OpenRouter: Free models"},
              {id:"f",date:"2026-10-01",headline:"MLX GGUF iOS",access:"Both | No-code"},
              {id:"g",date:"2026-12-30",headline:"No explicit match",atHomeUse:"MLX",access:"Laptop | Code"},
              {id:"h",date:"2026-12-30",headline:"MLX model",access:"Phone | Code"}
            ];
            Object.assign(state.filters,{search:"no results",priority:"High",source:"Other"});
            const previous=JSON.stringify(state.filters);
            const counts=quickViewCounts(rows,"");
            assert.deepEqual([...counts],[["mac",1],["gguf",1],["ios",1],["automation",1],["openrouter",1]]);
            assert.equal(JSON.stringify(state.filters),previous);
            for(const [id,count] of counts){
              state.filters=quickViewFilters(id);
              assert.equal(selectRadarRows(rows,"").matches.length,count);
            }
        """)

    def test_zero_counts_are_visible_and_dont_broaden_missing_dynamic_categories(self):
        self.check("""
            state.asOf=Date.parse("2026-12-30T12:00:00Z");
            const rows=[{id:"x",date:"2026-12-30",headline:"Automation",access:"No-code",category:"Different category"}];
            const counts=quickViewCounts(rows,"");
            assert.equal(counts.get("automation"),0);
            const markup=quickViewMarkup(counts);
            assert.match(markup,/data-quick-view="automation"/);
            assert.match(markup,/0 findings/);
            assert.match(markup,/Apple.*MLX.*mentions/i);
            assert.match(markup,/OpenRouter.*at capture/i);
            assert.doesNotMatch(markup,/disabled|guaranteed free/i);
            const values=quickViewFilters("automation");
            assert.equal(values.category,"Automation / Workflow Updates");
            assert.equal(matchesFilters(rows[0],"",false,values),false);
        """)

    def test_count_preview_does_not_replace_active_search(self):
        self.check("""
            state.asOf=Date.parse("2026-12-30T12:00:00Z");
            const row={headline:"A useful GGUF agent",date:"2026-12-30",access:"Laptop | Code"};
            state.filters.search='"useful GGUF"';
            assert.ok(matchesFilters(row,""));
            quickViewCounts([row],"");
            assert.equal(state.filters.search,'"useful GGUF"');
            assert.ok(matchesFilters(row,""));
            assert.ok(!matchesFilters({...row,headline:"Other GGUF"},""));
        """)
