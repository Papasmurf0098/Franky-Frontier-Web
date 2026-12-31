"""Recover from incompatible or retired filters without silently broadening discovery."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class RadarZeroRecovery(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_missing_dynamic_values_are_explicit_and_escaped(self):
        self.check("""
            const rows=[{category:"Known",sourceName:"Known publisher",runId:"FF-2026-12-30-000000"}];
            Object.assign(state.filters,{category:"<img src=x>",source:"Missing",runId:"FF-2025-01-01-000000"});
            const missing=missingRadarSelections(rows);
            assert.deepEqual(missing.map(x=>x.key),["category","source","runId"]);
            const markup=radarMissingMarkup(missing);
            assert.match(markup,/not in this edition/i);
            assert.match(markup,/data-recover-facet="category"/);
            assert.match(markup,/data-recover-facet="source"/);
            assert.match(markup,/data-recover-facet="runId"/);
            assert.match(markup,/&lt;img/);
            assert.doesNotMatch(markup,/<img/);
            assert.equal(state.filters.source,"Missing");
        """)

    def test_other_hidden_facets_offer_actual_recovery_counts(self):
        self.check(r"""
            state.asOf=Date.parse("2026-12-30T12:00:00Z");
            const rows=[
              {id:"a",headline:"Agent",access:"Phone | Code",priority:"Low",category:"Tools",date:"2026-12-29"},
              {id:"b",headline:"Agent",access:"Laptop | Code",priority:"High",category:"Tools",date:"2026-12-29"},
              {id:"c",headline:"Agent",access:"Phone | Code",priority:"High",category:"Other",date:"2026-12-29"},
              {id:"d",headline:"Unrelated",access:"Phone | Code",priority:"Low",category:"Tools",date:"2026-12-29"}
            ];
            Object.assign(state.filters,{priority:"High",access:"Phone",category:"Tools",search:"agent"});
            const before=JSON.stringify(state.filters);
            const selected=selectRadarRows(rows,"");
            assert.equal(selected.matches.length,0);
            const markup=radarRecoveryActions(selected,rows,"");
            assert.match(markup,/data-recover-facet="priority"[^>]*>Clear priority \(1\)/);
            assert.match(markup,/data-recover-facet="access"[^>]*>Clear device \(1\)/);
            assert.match(markup,/data-recover-facet="category"[^>]*>Clear category \(1\)/);
            assert.equal(JSON.stringify(state.filters),before);
        """)

    def test_recovery_suggestions_are_bounded_and_exclude_unavailable_button_duplicates(self):
        self.check("""
            const rows=[{sourceName:"Known",sourceTier:"Tier 1",headline:"GGUF"}];
            state.filters.source="Missing";
            const selection=selectRadarRows(rows,"");
            assert.match(radarRecoveryActions(selection,rows,""),/Clear publisher/);
            assert.equal(radarRecoveryActions(selection,rows,"",["source"]),"");
            assert.match(radarMissingMarkup(missingRadarSelections(rows)),/Clear unavailable publisher/);
        """)

    def test_at_most_three_effective_recoveries_even_with_many_active_facets(self):
        self.check("""
            state.asOf=Date.parse("2026-12-30T12:00:00Z");
            Object.assign(state.filters,{priority:"High",access:"Phone",barrier:"No-code",category:"Tools"});
            const base={priority:"High",access:"Phone | No-code",category:"Tools",date:"2026-12-29"};
            const rows=[{...base,priority:"Low"},{...base,access:"Laptop | No-code"},
                        {...base,access:"Phone | Code"},{...base,category:"Other"}];
            const selection=selectRadarRows(rows,"");
            const markup=radarRecoveryActions(selection,rows,"");
            assert.equal((markup.match(/data-recover-facet=/g)||[]).length,3);
            assert.equal(selection.matches.length,0);
        """)
