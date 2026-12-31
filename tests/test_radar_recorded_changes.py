"""A title similarity signal is not a repeated observation or an actual update."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class RadarRecordedChanges(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_repeat_markers_report_similar_prior_title_counts_not_sightings(self):
        self.check(r"""
            for(const [marker,label] of [["R2","1 similar title"],["R3","2 similar titles"],["R4","3+ similar titles"]]){
              const item={repeat:marker,priority:"Medium"};
              assert.equal(repeatTitleLabel(item),label);
              assert.ok(chips(item).includes(label));
              assert.doesNotMatch(chips(item),/Seen \d+x/i);
              assert.match(repeatEvidenceNote(item),/prior saved headlines/i);
              assert.match(repeatEvidenceNote(item),/not independent confirmation/i);
            }
            assert.equal(repeatTitleLabel({repeat:""}),"");
            assert.equal(repeatTitleLabel({repeat:"R99"}),"Recorded similarity signal");
            assert.doesNotMatch(repeatTitleLabel({repeat:"<img src=x>"}),/<img/);
            assert.match(watchCard({category:"Momentum",item:"Topic"}),/title similarity.*not independent confirmation/i);
        """)

    def test_status_filter_matches_only_saved_state_and_facet_counts(self):
        self.check(r"""
            const rows=[
              {id:"a",status:"Updated",sourceName:"Alpha",sourceTier:"Tier 1",headline:"GGUF"},
              {id:"b",status:"New",sourceName:"Alpha",sourceTier:"Tier 1",headline:"GGUF"},
              {id:"c",status:"Updated",sourceName:"Beta",sourceTier:"Tier 1",headline:"GGUF"},
              {id:"d",status:"Updated",sourceName:"Alpha",sourceTier:"Tier 3",headline:"GGUF"},
              {id:"e",status:"Updated",sourceName:"Alpha",sourceTier:"Tier 1",headline:"MLX"},
              {id:"f",status:"New",sourceName:"Alpha",sourceTier:"Tier 1",headline:"GGUF",repeat:"R4"}
            ];
            Object.assign(state.filters,{status:"Updated",source:"Alpha",tier:"Tier 1",mention:"gguf"});
            const out=selectRadarRows(rows,"");
            assert.deepEqual(out.matches.map(x=>x.id),["a"]);
            assert.equal(out.statusCounts.get("Updated"),1);
            assert.equal(out.statusCounts.get("New"),2);
            assert.equal(out.statusTotal,3);
            assert.equal(out.sourceCounts.get("Beta"),1);
            assert.equal(out.tierCounts.get("Tier 3"),1);
            assert.equal(out.counts.get("apple"),1);
            assert.deepEqual(rows.filter(x=>matchesFilters(x,"")).map(x=>x.id),["a"]);
            assert.ok(isFilteringRadar());
        """)

    def test_saved_status_sharing_clear_and_shortlist_are_consistent(self):
        self.check(r"""
            const values={status:"Updated",mention:"gguf"};
            assert.deepEqual(parseViewHash(makeSharedFragment("radar",values)).shared,values);
            assert.ok(parseViewHash("#radar?v=1&status=Verified").invalidView);
            Object.assign(state.filters,values);
            state.findings=[{id:"a",headline:"GGUF release",status:"Updated",repeat:"R4",score:4,priority:"Medium"},
              {id:"b",headline:"GGUF new",status:"New",score:5,priority:"High"}];
            assert.equal(buildRadarShortlist().total,1);
            assert.match(buildRadarShortlist().text,/Saved status: Updated/);
            assert.match(buildRadarShortlist().text,/3\+ similar titles/);
            assert.match(buildRadarShortlist().text,/not independent confirmation/);
            assert.ok(activeRadarFacets().some(x=>x.label==="Status: Updated"));
            els.statusFilter={value:"Updated"};renderFilteredViews=()=>{};
            assert.ok(clearRadarFacet("status"));
            assert.equal(state.filters.mention,"gguf");
            assert.equal(state.filters.status,"");
        """)

    def test_repeat_filter_and_status_are_independent(self):
        self.check(r"""
            const rows=[{id:"a",status:"New",repeat:"R2"},{id:"b",status:"Updated"},{id:"c",status:"Updated",repeat:"R3"}];
            Object.assign(state.filters,{repeat:"repeat",status:"Updated"});
            const selection=selectRadarRows(rows,"");
            assert.deepEqual(selection.matches.map(x=>x.id),["c"]);
            assert.equal(selection.statusCounts.get("New"),1);
            assert.equal(selection.statusCounts.get("Updated"),1);
            assert.ok(activeRadarFacets().some(x=>x.label==="Similar-title signal"));
        """)
