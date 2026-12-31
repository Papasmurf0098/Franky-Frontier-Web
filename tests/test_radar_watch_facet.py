"""Radar uses exact Watchlist membership as an independent, recoverable facet."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class RadarWatchFacet(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_membership_and_prospective_counts_across_other_facets(self):
        self.check(r"""
            const rows=normalizeFindings([
              {finding_id:"a",source_url:"https://a.test/one",headline:"Local TTS model",source_name:"A",source_tier:"Tier 1",status:"New"},
              {finding_id:"b",source_url:"https://b.test/one",headline:"Local TTS model",source_name:"B",source_tier:"Tier 3",status:"Updated"},
              {finding_id:"c",source_url:"https://a.test/two",headline:"Local speech synthesis",source_name:"A",source_tier:"Tier 1",status:"Updated"},
              {finding_id:"d",source_url:"https://b.test/two",headline:"Local speech synthesis",source_name:"B",source_tier:"Tier 3",status:"New"}
            ]);
            state.watchByUrl=indexWatchlist([{sourceUrl:rows[0].sourceUrl,needs:"Check actual device"}, {sourceUrl:rows[2].sourceUrl}]);
            state.findings=rows;
            state.filters={...RADAR_DEFAULT_FILTERS,watch:"linked",task:"tts"};
            const linked=selectRadarRows(rows,"");
            assert.deepEqual(linked.matches.map(x=>x.id),["a","c"]);
            assert.equal(linked.watchLinked,2);assert.equal(linked.watchUnlinked,2);
            assert.equal(linked.sourceCounts.get("A"),2);assert.equal(linked.sourceCounts.get("B")||0,0);
            assert.equal(linked.statusCounts.get("New"),1);
            assert.equal(linked.statusCounts.get("Updated"),1);
            assert.match(activeWatchNote(rows[0]),/Check actual device/);
            assert.equal(activeWatchNote(rows[1]),"");
            state.filters.source="B";
            const noMatches=selectRadarRows(rows,"");
            assert.equal(noMatches.matches.length,0);
            assert.equal(noMatches.watchLinked,0);assert.equal(noMatches.watchUnlinked,2);
            assert.match(radarRecoveryActions(noMatches,rows,""),/Clear Watchlist context \(2\)/);
            state.filters.watch="unlinked";
            assert.deepEqual(selectRadarRows(rows,"").matches.map(x=>x.id),["b","d"]);
            assert.deepEqual(rows.filter(x=>matchesFilters(x,"")).map(x=>x.id),["b","d"]);
            assert.ok(isFilteringRadar());assert.ok(activeRadarFacets().some(x=>x.key==="watch"));
            assert.equal(activeWatchNote(rows[0]),"");
            // Identical title, different URL did not transfer the first story's status.
            assert.equal(watchRowsFor(rows[1].sourceUrl).length,0);
        """)

    def test_watch_filter_share_and_old_link_compatibility(self):
        self.check(r"""
            const values={watch:"linked",task:"tts",period:"30",source:"A"};
            assert.deepEqual(parseViewHash(makeSharedFragment("radar",values)).shared,values);
            assert.equal(parseViewHash("#radar?v=1&watch=none").invalidView,true);
            assert.equal(parseViewHash("#radar?v=1&task=tts").shared.watch,undefined);
            assert.equal(parseViewHash("#wire?v=1&watch=linked").invalidView,true);
        """)
