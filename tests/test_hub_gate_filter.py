"""Exact catalog gate and contradictory license metadata, without availability claims."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class HubGateFilter(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_catalog_scope_gate_evidence_and_conflicting_license(self):
        self.check("""
            const item={sourceName:"Hugging Face: Trending GGUF",sourceUrl:"https://huggingface.co/org/model",
              summary:"Trending GGUF model on Hugging Face, license mit.",
              notes:"12 likes and 40 downloads on Hugging Face; access gate: explicitly not gated"};
            assert.equal(hubModelEvidence(item).gating,"explicitly not gated");
            assert.match(hubModelDetail(item),/explicitly not gated/);
            assert.match(hubModelDetail(item),/not verified rights/);
            for(const bad of ["https://huggingface.co/org/model/tree/main","https://huggingface.co/spaces/org/model",
               "https://huggingface.co/org/model?query=x","https://huggingface.co/org/model#section",
               "https://huggingface.co/org/model.git","https://huggingface.co/org/model.GIT","https://huggingface.co/org/model--x"]){
                assert.equal(hubModelEvidence({...item,sourceUrl:bad}),null,bad);
            }
            const conflict={...item,notes:"12 likes and 40 downloads on Hugging Face; conflicting license tags"};
            assert.equal(hubModelEvidence(conflict).license,"");
            assert.equal(hubModelEvidence(conflict).licenseConflict,true);
            assert.match(hubModelDetail(conflict),/Conflicting recorded license tags/);
            assert.equal(matchesHubLicense(hubModelEvidence(conflict),"conflict"),true);
            assert.equal(matchesHubLicense(hubModelEvidence(conflict),"tag:mit"),false);
            assert.equal(matchesHubLicense(hubModelEvidence(conflict),"missing"),false);
            const disagree={...item,signal:"12 likes and 40 downloads on Hugging Face; gated access (manual approval)"};
            assert.equal(hubModelEvidence(disagree).gating,"conflicting recorded gate metadata");
            assert.ok(matchesHubGate(hubModelEvidence(disagree),"unknown"));
            assert.ok(!matchesHubGate(hubModelEvidence(disagree),"not-gated"));
            state.filters.gate="unknown";
            assert.match(activeLicenseNote({...item,notes:""}),/Access gate: Not recorded/);
            const tag="custom-";
            assert.equal(hubModelEvidence({...item,summary:"Trending GGUF model on Hugging Face, license "+tag+"."}).license,tag);
            assert.equal(parseViewHash(makeSharedFragment("radar",{license:"tag:"+tag})).shared.license,"tag:"+tag);
        """)

    def test_gate_intersects_license_status_and_other_facets_with_prospective_counts(self):
        self.check("""
            const item=(id,license,gate,status="New",source="Hugging Face: Trending GGUF")=>({
              id,sourceUrl:"https://huggingface.co/org/"+id,sourceName:source,sourceTier:"Tier 3",status,
              headline:"Model",summary:"Trending GGUF model on Hugging Face"+(license?", license "+license:"")+".",
              notes:"12 likes and 40 downloads on Hugging Face"+(gate?"; "+gate:"")});
            const rows=[item("a","mit","access gate: explicitly not gated"),item("b","mit","gated access (manual approval)"),
              item("c","apache-2.0","access gate: explicitly not gated"),item("d","mit",""),
              item("e","mit","access gate: explicitly not gated","Updated"),
              item("f","mit","conflicting license tags"),item("g","mit","access gate: explicitly not gated","New","Other source")];
            state.findings=rows;state.filters={...RADAR_DEFAULT_FILTERS,license:"tag:mit",gate:"not-gated",status:"New"};
            let selection=selectRadarRows(rows,"");
            assert.deepEqual(selection.matches.map(r=>r.id),["a"]);
            assert.equal(selection.gateTotal,3);assert.equal(selection.gateCounts.get("not-gated"),1);
            assert.equal(selection.gateCounts.get("gated"),1);assert.equal(selection.gateCounts.get("unknown"),1);
            assert.equal(selection.licenseCounts.get("apache-2.0"),1);
            assert.equal(selection.statusCounts.get("Updated"),1);
            assert.deepEqual(rows.filter(r=>matchesFilters(r,"")).map(r=>r.id),["a"]);
            state.filters.gate="unknown";
            assert.deepEqual(selectRadarRows(rows,"").matches.map(r=>r.id),["d"]);
            state.filters.license="conflict";
            assert.deepEqual(selectRadarRows(rows,"").matches.map(r=>r.id),["f"]);
            state.filters.gate="gated";
            selection=selectRadarRows(rows,"");
            assert.match(radarRecoveryActions(selection,rows,""),/Clear Hub access gate \\(1\\)/);
            assert.ok(activeRadarFacets().some(x=>x.key==="gate"));
            assert.ok(isFilteringRadar());
        """)

    def test_gate_share_and_invalid_fragment(self):
        self.check("""
            const values={license:"tag:mit",gate:"not-gated",source:"Hugging Face: Trending GGUF"};
            assert.deepEqual(parseViewHash(makeSharedFragment("radar",values)).shared,values);
            assert.equal(parseViewHash("#radar?v=1&license=conflict&gate=unknown").shared.gate,"unknown");
            assert.equal(parseViewHash("#radar?v=1&gate=anything").invalidView,true);
            assert.equal(parseViewHash("#wire?v=1&gate=gated").invalidView,true);
        """)

    def test_task_and_library_claims_are_not_transferred_to_another_repo_path_or_conflict(self):
        self.check("""
            const item={sourceName:"Hugging Face: Trending GGUF",sourceUrl:"https://huggingface.co/org/model",
              summary:"Trending GGUF model on Hugging Face, license mit.",
              notes:"12 likes and 40 downloads on Hugging Face; task tag: text-to-speech; library tag: mlx",
              signal:"12 likes and 40 downloads on Hugging Face; task tag: automatic-speech-recognition; library tag: transformers"};
            assert.equal(catalogTaskTag(item),"");
            assert.deepEqual(taskEvidence(item),[]);
            assert.equal(hubModelEvidence(item).library,"");
            assert.match(hubModelDetail(item),/Conflicting recorded task tags/);
            assert.match(hubModelDetail(item),/Conflicting recorded library tags/);
            const wrong={...item,sourceUrl:"https://huggingface.co/org/model/tree/main",signal:""};
            assert.equal(catalogTaskTag(wrong),"");
            assert.deepEqual(taskEvidence(wrong),[]);
            const valid={...item,signal:item.notes};
            assert.equal(catalogTaskTag(valid),"text-to-speech");
            assert.equal(hubModelEvidence(valid).library,"mlx");
            assert.equal(hubModelEvidence(valid).task,"text-to-speech");
            const first=hubModelEvidence(valid),again=hubModelEvidence(valid);
            assert.equal(first,again);
            valid.signal=item.signal;
            assert.notEqual(hubModelEvidence(valid),first);
            assert.equal(hubModelEvidence(valid).task,"");
            assert.equal(hubModelEvidence(valid).library,"");
        """)

    def test_detail_discovery_actions_only_offer_recorded_exact_values(self):
        self.check("""
          const item={sourceName:"Hugging Face: Trending GGUF",sourceUrl:"https://huggingface.co/org/model",
             summary:"Trending GGUF model on Hugging Face, license mit.",
             notes:"3 likes and 5 downloads on Hugging Face; access gate: explicitly not gated"};
          const markup=hubModelDetail(item);
          assert.match(markup,/data-hub-license="tag:mit"/);
          assert.match(markup,/data-hub-gate="not-gated"/);
          assert.doesNotMatch(hubModelDetail({...item,notes:""}),/data-hub-gate=/);
          assert.doesNotMatch(hubModelDetail({...item,notes:"; conflicting license tags"}),/data-hub-license="tag:mit"/);
          assert.equal(hubModelDetail({...item,sourceUrl:"https://other.test/a/model"}),"");
          assert.equal(hubDiscoveryChoice("license","tag:mit",[item]),true);
          assert.equal(hubDiscoveryChoice("license","tag:apache-2.0",[item]),false);
          assert.equal(hubDiscoveryChoice("gate","not-gated",[item]),true);
          assert.equal(hubDiscoveryChoice("gate","unknown",[item]),false);
          assert.equal(hubDiscoveryChoice("source","mit",[item]),false);
        """)
