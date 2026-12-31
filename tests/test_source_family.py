"""Recorded publisher families group configured sources, not article subjects."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class SourceFamily(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_radar_family_and_exact_publisher_are_independent_counted_facets(self):
        self.check(r"""
          const rows=[
            {id:"a",headline:"Alpha",company:"HF",sourceName:"HF Models",breakdown:{solo:5},status:"New"},
            {id:"b",headline:"Beta",company:"HF",sourceName:"HF Blog",breakdown:{solo:4},status:"New"},
            {id:"c",headline:"HF",company:"Other",sourceName:"Other",breakdown:{solo:5},status:"New"},
            {id:"d",headline:"Gamma",company:"HF",sourceName:"HF Models",breakdown:{solo:3},status:"New"}
          ];
          state.filters={...RADAR_DEFAULT_FILTERS,family:"HF",source:"HF Models",homeScore:"strong"};
          const out=selectRadarRows(rows,"");
          assert.deepEqual(out.matches.map(x=>x.id),["a"]);
          assert.equal(out.familyCounts.get("HF"),1);assert.equal(out.familyTotal,1);
          assert.equal(out.sourceCounts.get("HF Blog"),1);assert.equal(out.sourceTotal,2);
          assert.equal(out.homeScoreTotal,2);
          assert.deepEqual(rows.filter(x=>matchesFilters(x,"")).map(x=>x.id),["a"]);
          state.filters.source="";
          assert.deepEqual(selectRadarRows(rows,"").matches.map(x=>x.id),["a","b"]);
          assert.equal(selectRadarRows(rows,"").familyCounts.get("Other"),1);
        """)

    def test_wire_family_prospective_counts_and_exact_matching(self):
        self.check(r"""
          const rows=[
            {url:"https://x.test/a",headline:"Alpha",sourceName:"HF Models",company:"HF"},
            {url:"https://x.test/b",headline:"Beta",sourceName:"HF Blog",company:"HF"},
            {url:"https://x.test/c",headline:"HF",sourceName:"Other",company:"Other"},
            {url:"https://x.test/d",headline:"Gamma",sourceName:"HF Models",company:"HF"}
          ];
          state.findingsByUrl=indexFindings([{sourceUrl:rows[0].url,id:"a"},{sourceUrl:rows[2].url,id:"c"}]);
          const out=selectWireRows(rows,{family:"HF",source:"HF Models",onlyScored:true});
          assert.deepEqual(out.pool.map(x=>x.url),[rows[0].url]);
          assert.equal(out.sourceCounts.get("HF Blog"),0);assert.equal(out.sourceCounts.get("HF Models"),1);
          assert.equal(out.familyCounts.get("HF"),1);assert.equal(out.familyTotal,1);
          assert.equal(out.scoredCount,1);assert.equal(out.potentialTotal,1);
          assert.deepEqual(selectWireRows(rows,{family:"HF"}).pool.map(x=>x.url),[rows[0].url,rows[1].url,rows[3].url]);
          assert.equal(selectWireRows(rows,{family:"HF",onlyScored:true}).familyCounts.get("Other"),1);
        """)

    def test_share_and_family_action_only_for_multiple_recorded_publishers(self):
        self.check(r"""
          const a={id:"a",company:"Google",sourceName:"Google Blog"};
          state.findings=[a,{id:"b",company:"Google",sourceName:"Google Developers"},{id:"c",company:"Other",sourceName:"Other"}];
          assert.match(radarFamilyAction(a),/data-radar-family="Google"/);
          assert.equal(radarFamilyAction(state.findings[2]),"");
          for(const page of ["radar","wire","timeline"]) {
            assert.equal(parseViewHash(makeSharedFragment(page,{family:"Google"})).shared.family,"Google");
          }
          state.filters={...RADAR_DEFAULT_FILTERS,family:"Google"};
          assert.match(activeFacetMarkup(),/Publisher family: Google/);
          assert.equal(quickViewFilters("mac").family,"");
          for(const invalid of [null,{},[],42,"  Google","Google ","Google\nFamily","x".repeat(161)]) assert.equal(recordedPublisherFamily({company:invalid}),"");
          assert.equal(recordedPublisherFamily(a),"Google");
        """)
