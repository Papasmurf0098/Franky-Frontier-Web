"""Extended task filters distinguish catalog labels, explicit mentions and hypotheses."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class ExtendedTaskEvidence(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_explicit_mentions_and_nonmatches(self):
        self.check(r"""
          const ids=row=>taskEvidence(row).map(x=>x.id);
          assert.deepEqual(ids({headline:"Multi-vector embedding models and reranking",summary:"Text generation on an inference server"}),["embedding","ranking","text-generation","serving"]);
          assert.deepEqual(ids({headline:"Sentence similarity and semantic search",summary:"Model serving"}),["embedding","serving"]);
          assert.deepEqual(ids({headline:"No text generation yet; inference engine comparison"}),["text-generation","serving"]);
          assert.deepEqual(ids({headline:"AI model, inference, GGUF, feature extraction, image embeddings",summary:"A ranking of popular models; image-text-to-text"}),["vision"]);
          assert.deepEqual(ids({headline:"Video-text-to-text and text-to-image"}),["image"]);
          assert.deepEqual(ids({headline:"Generic model",atHomeUse:"Text generation and semantic search",notes:"model serving"}),[]);
          assert.match(taskDetails({headline:"Text generation question"}),/not verified capability/);
        """)

    def test_catalog_tags_are_exact_scoped_and_do_not_imply_rag(self):
        self.check("""
          const item={headline:"Synthetic catalog row",sourceName:"Hugging Face: Trending GGUF",sourceUrl:"https://huggingface.co/synthetic/model"};
          for(const [tag,id] of [["sentence-similarity","embedding"],["text-ranking","ranking"],["text-retrieval","ranking"],["text-generation","text-generation"],["text2text-generation","text-generation"]]){
            const row={...item,notes:"task tag: "+tag};
            assert.deepEqual(taskEvidence(row),[{id,term:tag,field:"Catalog task tag"}]);
            assert.deepEqual(taskEvidence({...row,sourceName:"Other publisher"}),[]);
            assert.deepEqual(taskEvidence({...row,sourceUrl:"https://other.test/synthetic/model"}),[]);
            assert.deepEqual(taskEvidence({...row,notes:"task tag: "+tag+"-other"}),[]);
          }
          const row={...item,notes:"task tag: feature-extraction"};
          assert.deepEqual(taskEvidence(row),[]);
          row.notes="task tag: sentence-similarity";
          assert.equal(taskEvidence(row)[0].id,"embedding");
        """)

    def test_combined_prospective_filters_wire_radar_share_and_evidence(self):
        self.check("""
          const base={sourceName:"Publisher",sourceTier:"Tier 1",access:"Laptop | Code",priority:"High"};
          const radar=[{...base,id:"a",headline:"MLX text embeddings",sourceUrl:"https://example.test/a"},
           {...base,id:"b",headline:"MLX text generation",sourceUrl:"https://example.test/b"},
           {...base,id:"c",headline:"GGUF text embeddings",sourceUrl:"https://example.test/c"},
           {...base,id:"d",headline:"MLX reranking",sourceUrl:"https://example.test/d",access:"Phone | Code"}];
          Object.assign(state.filters,{mention:"apple",access:"Laptop",task:"embedding"});
          const r=selectRadarRows(radar,"");
          assert.deepEqual(r.matches.map(x=>x.id),["a"]);
          assert.equal(r.taskCounts.get("embedding"),1);assert.equal(r.taskCounts.get("text-generation"),1);
          assert.equal(r.taskCounts.get("ranking"),0);
          const wire=radar.map(x=>({...x,url:x.sourceUrl}));
          state.filters.search="MLX";
          const w=selectWireRows(wire,{task:"embedding",source:"Publisher"});
          assert.deepEqual(w.pool.map(x=>x.id),["a"]);assert.equal(w.taskCounts.get("text-generation"),1);
          for(const task of ["embedding","ranking","text-generation","serving"]){
            assert.deepEqual(parseViewHash(makeSharedFragment("radar",{task,access:"Laptop"})).shared,{task,access:"Laptop"});
            assert.deepEqual(parseViewHash(makeSharedFragment("timeline",{task,scope:"all"})).shared,{task,scope:"all"});
          }
          assert.match(wireTaskLeadMarkup(wire[0],"embedding"),/text embeddings/);
          assert.match(buildRadarShortlist([radar[0]]).text,/text embeddings/i);
        """)

    def test_preflight_and_workflow_references_stay_conditional(self):
        self.check("""
          state.tools=[{id:"docling",name:"Docling"},{id:"ollama",name:"Ollama"}];
          const base={id:"F-1",sourceName:"Publisher",sourceUrl:"https://example.test/a"};
          for(const [headline,check,filter] of [["Text embeddings","dimension","workflow:documents"],
            ["Reranking","ranking","workflow:documents"],["Text generation","chat template","workflow:model-serving"],
            ["Inference server","authentication","workflow:model-serving"]]){
            const row={...base,headline};
            assert.match(practicalPreflight(row)[0],new RegExp(check,"i"));
            assert.deepEqual(workflowReferences(row).map(x=>x.filter),[filter]);
            assert.match(workflowReferenceMarkup(row,"detail"),/not verified compatibility/);
            assert.deepEqual(practicalPreflight({...row,notes:"Flags: availability_unverified."}),[]);
          }
          const row={...base,headline:"Text embeddings and reranking"};
          assert.equal(workflowReferences(row).length,1);
          assert.equal(practicalPreflight(row).length,2);
        """)
