"""Exact retained Radar publishers and saved tiers, not an endorsement."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class RadarSourceFacets(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_exact_source_tier_and_mention_with_prospective_counts(self):
        self.check("""
            const rows=[
              {id:"a",sourceName:"Alpha",sourceTier:"Tier 1",headline:"GGUF",priority:"High"},
              {id:"b",sourceName:"Alpha news",sourceTier:"Tier 1",headline:"GGUF",priority:"High"},
              {id:"c",sourceName:"Alpha",sourceTier:"Tier 3",headline:"GGUF",priority:"High"},
              {id:"d",sourceName:"Alpha",sourceTier:"Tier 1",headline:"Ollama",priority:"High"},
              {id:"e",sourceName:"Alpha",sourceTier:"Tier 1",headline:"GGUF",priority:"Low"},
              {id:"f",sourceName:"Unknown",headline:"GGUF",priority:"High"}
            ];
            Object.assign(state.filters,{source:"Alpha",tier:"Tier 1",mention:"gguf",priority:"High"});
            const selection=selectRadarRows(rows,"");
            assert.deepEqual(selection.matches.map(x=>x.id),["a"]);
            assert.equal(selection.sourceCounts.get("Alpha"),1);
            assert.equal(selection.sourceCounts.get("Alpha news"),1);
            assert.equal(selection.sourceTotal,2);
            assert.equal(selection.tierCounts.get("Tier 1"),1);
            assert.equal(selection.tierCounts.get("Tier 3"),1);
            assert.equal(selection.tierTotal,2);
            assert.equal(selection.counts.get("gguf"),1);
            assert.equal(selection.counts.get("ollama"),1);
            assert.equal(selection.total,2);
            assert.equal(rows.filter(x=>matchesFilters(x,"")).length,1);
            Object.assign(state.filters,{source:"",tier:"",mention:"",priority:""});
            assert.deepEqual(selectRadarRows(rows,"").matches,rows);
        """)

    def test_zero_and_retired_publisher_stay_explicit(self):
        self.check("""
            const rows=[{sourceName:"Present",sourceTier:"Tier 1",headline:"GGUF"}];
            Object.assign(state.filters,{source:"Retired",tier:"Tier 2"});
            const out=selectRadarRows(rows,"");
            assert.equal(out.matches.length,0);
            const choices=radarSourceChoices(rows,out);
            assert.deepEqual(choices,[["All publishers (0)",""],["Present (0)","Present"],
              ["Retired (not in this edition)","Retired"]]);
            assert.equal(out.tierCounts.get("Tier 2")||0,0);
            assert.ok(isFilteringRadar());
        """)

    def test_source_and_saved_tier_round_trip_and_clear_independently(self):
        self.check("""
            const data={source:"Alpha & Beta",tier:"Tier 3",mention:"gguf"};
            assert.deepEqual(parseViewHash(makeSharedFragment("radar",data)).shared,data);
            assert.ok(parseViewHash("#radar?v=1&tier=trusted").invalidView);
            assert.ok(parseViewHash("#radar?v=1&source=%00").invalidView);
            Object.assign(state.filters,data);
            els.radarSourceFilter={value:data.source};
            let renders=0;renderFilteredViews=()=>{renders++};
            assert.ok(activeRadarFacets().some(x=>x.label==="Publisher: Alpha & Beta"));
            assert.ok(activeRadarFacets().some(x=>x.label==="Saved tier: Tier 3"));
            assert.ok(clearRadarFacet("source"));
            assert.equal(state.filters.tier,"Tier 3");assert.equal(state.filters.mention,"gguf");
            assert.equal(renders,1);
        """)

    def test_source_health_shortcut_is_exact_and_escaped(self):
        self.check("""
            const name='<img src=x> & Alpha';
            const html=sourceCard({name,status:"ok"},3,7);
            assert.match(html,/7 on Radar/);
            assert.match(html,/data-radar-source="&lt;img/);
            assert.doesNotMatch(html,/<img/);
            assert.doesNotMatch(sourceCard({name,status:"ok"},3,0),/on Radar/);
            assert.match(radarPublisherAction({sourceName:name}),/data-radar-source="&lt;img/);
            assert.equal(radarPublisherAction({company:"Not the publisher"}),"");
        """)

    def test_shortlist_respects_saved_tier_and_source(self):
        self.check("""
            state.findings=normalizeFindings([
              {finding_id:"a",source_name:"Alpha",source_tier:"Tier 1",headline:"First",score:4},
              {finding_id:"b",source_name:"Alpha",source_tier:"Tier 3",headline:"Second",score:3},
              {finding_id:"c",source_name:"Beta",source_tier:"Tier 1",headline:"Third",score:2}
            ]);
            Object.assign(state.filters,{source:"Alpha",tier:"Tier 1"});
            const output=buildRadarShortlist();
            assert.equal(output.total,1);
            assert.match(output.text,/First/);
            assert.match(output.text,/Publisher: Alpha/);
            assert.match(output.text,/Saved tier: Tier 1/);
            assert.doesNotMatch(output.text,/Second|Third/);
        """)

    def test_empty_result_recovery_suggests_only_effective_single_removals(self):
        self.check(r"""
            const rows=[
              {sourceName:"Alpha",sourceTier:"Tier 1",headline:"Ollama"},
              {sourceName:"Beta",sourceTier:"Tier 1",headline:"GGUF"},
              {sourceName:"Alpha",sourceTier:"Tier 2",headline:"GGUF"}
            ];
            Object.assign(state.filters,{source:"Alpha",tier:"Tier 1",mention:"gguf"});
            const selected=selectRadarRows(rows,"");
            assert.equal(selected.matches.length,0);
            const recovery=radarRecoveryActions(selected);
            assert.match(recovery,/data-recover-facet="source"[^>]*>Clear publisher \(1\)/);
            assert.match(recovery,/data-recover-facet="tier"[^>]*>Clear saved tier \(1\)/);
            assert.match(recovery,/data-recover-facet="mention"[^>]*>Clear source mention \(1\)/);
            state.filters.search="never matches";
            assert.equal(radarRecoveryActions(selectRadarRows(rows,"")),"");
        """)
