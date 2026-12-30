"""Explicit Hub metadata is a source lead, not verified rights or compatibility."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class HubLicenseEvidence(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_catalog_scope_and_bounded_metadata(self):
        self.check(r"""
            const item={sourceName:"Hugging Face: Trending GGUF",sourceUrl:"https://huggingface.co/a/model",
              summary:"Trending GGUF model on Hugging Face, license other.",
              notes:"35 likes and 100 downloads on Hugging Face; task tag: text-to-speech; library tag: mlx; gated access (manual approval). Community caution"};
            const result=hubModelEvidence(item);
            assert.deepEqual(result,{license:"other",format:"GGUF",task:"text-to-speech",library:"mlx",gating:"manual approval"});
            const html=hubModelDetail(item);
            assert.match(html,/Model catalog at capture/);assert.match(html,/Other.*custom license/i);
            assert.match(html,/manual approval/);assert.match(html,/not verified/i);
            assert.match(html,/GGUF/);assert.match(html,/text-to-speech/);assert.match(html,/mlx/);
            assert.equal(hubModelEvidence({...item,sourceName:"Other publisher"}),null);
            assert.equal(hubModelEvidence({...item,sourceUrl:"https://foreign.test/model"}),null);
            const missing=hubModelEvidence({...item,summary:"Trending GGUF model on Hugging Face.",notes:""});
            assert.equal(missing.license,"");assert.equal(missing.gating,"");
            assert.match(hubModelDetail({...item,summary:"Trending GGUF model on Hugging Face.",notes:""}),/Access gate.*Not recorded/i);
            const mlx=hubModelEvidence({...item,sourceName:"Hugging Face: Trending MLX",summary:"Trending MLX catalog model on Hugging Face, license apache-2.0.",notes:"; library tag: mlx"});
            assert.equal(mlx.format,"MLX catalog");assert.equal(mlx.license,"apache-2.0");
            const malformed=hubModelEvidence({...item,summary:"Trending GGUF model on Hugging Face, license <script>."});
            assert.equal(malformed.license,"");assert.doesNotMatch(hubModelDetail({...item,summary:"Trending GGUF model on Hugging Face, license <script>."}),/<script>/);
        """)

    def test_catalog_facet_counts_are_exact_and_do_not_change_other_filters(self):
        self.check(r"""
            const hub=(id,source,license,status)=>({id,sourceName:source,sourceUrl:"https://huggingface.co/a/"+id,headline:"Model",summary:"Trending GGUF model on Hugging Face"+(license?", license "+license:"")+".",status,sourceTier:"Tier 3"});
            const rows=[hub("a","Hugging Face: Trending GGUF","apache-2.0","New"),
              hub("b","Hugging Face: Trending GGUF","other","New"),
              hub("c","Hugging Face: Trending MLX","apache-2.0","Updated"),
              hub("d","Hugging Face: Trending MLX","","New"),
              {...hub("e","Other publisher","apache-2.0","New"),sourceUrl:"https://other.test/model"}];
            state.findings=rows;state.filters={...RADAR_DEFAULT_FILTERS,license:"tag:apache-2.0",status:"New"};
            const out=selectRadarRows(rows,"");
            assert.deepEqual(out.matches.map(x=>x.id),["a"]);
            assert.equal(out.licenseTotal,4);assert.equal(out.licenseAny,3);assert.equal(out.licenseMissing,1);
            assert.equal(out.licenseCounts.get("apache-2.0"),1);assert.equal(out.licenseCounts.get("other"),1);
            assert.equal(out.statusCounts.get("Updated"),1);
            assert.deepEqual(rows.filter(x=>matchesFilters(x,"")).map(x=>x.id),["a"]);
            state.filters.license="missing";assert.deepEqual(selectRadarRows(rows,"").matches.map(x=>x.id),["d"]);
            state.filters.license="hub";assert.deepEqual(selectRadarRows(rows,"").matches.map(x=>x.id),["a","b","d"]);
            state.filters.license="tag:mit";
            const missing=selectRadarRows(rows,"");
            assert.match(radarRecoveryActions(missing,rows,""),/Clear Hub license tag \(4\)/);
            assert.ok(activeRadarFacets().some(x=>x.key==="license"));assert.ok(isFilteringRadar());
        """)

    def test_tag_share_is_validated_and_legacy_links_still_work(self):
        self.check(r"""
            const values={license:"tag:apache-2.0",access:"Laptop",period:"30"};
            assert.deepEqual(parseViewHash(makeSharedFragment("radar",values)).shared,values);
            assert.equal(parseViewHash("#radar?v=1&license=tag%3A%3Cscript%3E").invalidView,true);
            assert.equal(parseViewHash("#wire?v=1&license=hub").invalidView,true);
            assert.equal(parseViewHash("#radar?v=1&license=missing").shared.license,"missing");
            assert.equal(parseViewHash("#radar?v=1&task=tts").shared.license,undefined);
        """)
