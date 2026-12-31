"""Task discovery uses source words/explicit Hub tags, not generated capability claims."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class RadarTaskLeads(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_exact_source_text_and_negation_remain_mentions(self):
        self.check(r"""
            const item={headline:"Can it do TTS? No speech recognition yet",summary:"RAG and text-to-image example",
              atHomeUse:"Voice cloning",notes:"Task tag: automatic-speech-recognition"};
            const evidence=taskEvidence(item);
            assert.deepEqual(evidence.map(x=>x.id),["tts","asr","rag","image"]);
            assert.deepEqual(evidence.map(x=>x.field),["Headline","Headline","Summary","Summary"]);
            assert.match(taskDetails(item),/not verified capability/i);
            assert.deepEqual(taskEvidence({headline:"rag doll, ttsish, asr123",atHomeUse:"TTS, transcription, RAG, text-to-image"}),[]);
        """)

    def test_catalog_task_tag_requires_exact_saved_source_and_provider(self):
        self.check("""
            const source={sourceName:"Hugging Face: Trending MLX",sourceUrl:"https://huggingface.co/synthetic/audio",
              headline:"Synthetic model",notes:"Flags: speculative. 20 likes on Hugging Face; task tag: text-to-speech; library tag: mlx"};
            const match=taskEvidence(source);
            assert.deepEqual(match,[{id:"tts",term:"text-to-speech",field:"Catalog task tag"}]);
            assert.deepEqual(taskEvidence({...source,sourceName:"Different publisher"}),[]);
            assert.deepEqual(taskEvidence({...source,sourceUrl:"https://unrelated.test/synthetic/audio"}),[]);
            assert.deepEqual(taskEvidence({...source,notes:"task tag: tts-ish"}),[]);
            assert.deepEqual(taskEvidence({...source,notes:"task tag: automatic-speech-recognition"}).map(x=>x.id),["asr"]);
            assert.deepEqual(taskEvidence({...source,notes:"task tag: feature-extraction"}),[]);
        """)

    def test_combined_facets_and_prospective_counts_are_exact_for_each_dimension(self):
        self.check("""
            state.asOf=Date.parse("2026-12-30T12:00:00Z");
            const base={sourceName:"Alpha",sourceTier:"Tier 1",status:"Updated",date:"2026-12-29",access:"Laptop | Code"};
            const rows=[
              {...base,id:"a",headline:"MLX TTS",summary:"Speech synthesis"},
              {...base,id:"b",headline:"MLX ASR"},
              {...base,id:"c",headline:"GGUF TTS"},
              {...base,id:"d",headline:"MLX TTS",sourceName:"Beta"},
              {...base,id:"e",headline:"MLX TTS",sourceTier:"Tier 3"},
              {...base,id:"f",headline:"MLX TTS",status:"New"},
              {...base,id:"g",headline:"MLX TTS",access:"Phone | Code"},
              {...base,id:"h",headline:"MLX TTS",date:"2026-10-01"}
            ];
            Object.assign(state.filters,{source:"Alpha",tier:"Tier 1",status:"Updated",mention:"apple",task:"tts",
              access:"Laptop",period:"30"});
            const out=selectRadarRows(rows,"");
            assert.deepEqual(out.matches.map(x=>x.id),["a"]);
            assert.equal(out.taskCounts.get("tts"),1);assert.equal(out.taskCounts.get("asr"),1);
            assert.equal(out.taskTotal,2);assert.equal(out.taskAny,2);
            assert.equal(out.counts.get("gguf"),1);assert.equal(out.counts.get("apple"),1);
            assert.equal(out.sourceCounts.get("Beta"),1);assert.equal(out.tierCounts.get("Tier 3"),1);
            assert.equal(out.statusCounts.get("New"),1);
            assert.deepEqual(rows.filter(x=>matchesFilters(x,"")).map(x=>x.id),["a"]);
        """)

    def test_share_clear_shortlist_and_task_evidence_are_safe(self):
        self.check("""
            const values={task:"tts",mention:"apple",access:"Laptop"};
            assert.deepEqual(parseViewHash(makeSharedFragment("radar",values)).shared,values);
            assert.ok(parseViewHash("#radar?v=1&task=bogus").invalidView);
            Object.assign(state.filters,values);
            state.findings=[{id:"a",headline:"MLX <img src=x> TTS",access:"Laptop | Code",priority:"High",score:4},
              {id:"b",headline:"MLX ASR",access:"Laptop | Code",priority:"High",score:5}];
            assert.equal(buildRadarShortlist().total,1);
            assert.match(buildRadarShortlist().text,/Task: Speech synthesis/);
            assert.match(buildRadarShortlist().text,/Task leads.*TTS.*not verified capability/);
            assert.match(activeTaskNote(state.findings[0]),/TTS/);
            assert.doesNotMatch(taskDetails(state.findings[0]),/<img/);
            assert.ok(activeRadarFacets().some(x=>x.key==="task"));
            els.taskFilter={value:"tts"};renderFilteredViews=()=>{};
            assert.ok(clearRadarFacet("task"));assert.equal(state.filters.mention,"apple");
            assert.equal(state.filters.access,"Laptop");assert.equal(activeTaskNote(state.findings[0]),"");
        """)

    def test_catalog_and_source_text_same_group_count_once(self):
        self.check("""
            const row={sourceName:"Hugging Face: Trending MLX",sourceUrl:"https://huggingface.co/synthetic/audio",
                 headline:"TTS model",notes:"task tag: text-to-speech"};
            assert.equal(taskEvidence(row).length,2);
            const out=selectRadarRows([row],"");
            assert.equal(out.taskAny,1);assert.equal(out.taskCounts.get("tts"),1);
            row.notes="task tag: automatic-speech-recognition";
            assert.equal(taskEvidence(row).find(x=>x.field==="Catalog task tag").id,"asr");
        """)

    def test_authoritative_catalog_task_tag_is_searchable_but_unrelated_notes_are_not(self):
        self.check("""
            const radar={sourceName:"Hugging Face: Trending MLX",sourceUrl:"https://huggingface.co/synthetic/audio",
                headline:"Synthetic model",summary:"Catalog listing",notes:"20 likes; task tag: text-to-speech; library tag: mlx"};
            const wire={sourceName:radar.sourceName,url:radar.sourceUrl,headline:radar.headline,summary:radar.summary,signal:"20 likes; task tag: text-to-speech"};
            assert.ok(matchesSearch(radar,"text-to-speech"));
            assert.ok(matchesSearch(wire,"text-to-speech"));
            assert.ok(!matchesSearch({...radar,sourceName:"Unrelated publisher"},"text-to-speech"));
            assert.ok(!matchesSearch({...radar,sourceUrl:"https://unrelated.test/audio"},"text-to-speech"));
            assert.ok(!matchesSearch(radar,"library tag"));
            assert.ok(matchesSearch({...radar,notes:"task tag: text-generation"},"text-generation"));
        """)

    def test_coding_visual_document_video_groups_require_explicit_evidence(self):
        self.check(r"""
          const row={headline:"Coding agents with vision-language models",summary:"No OCR yet; text-to-video is a comparison"};
          assert.deepEqual(taskEvidence(row).map(x=>x.id),["coding","vision","document","video"]);
          assert.deepEqual(taskEvidence(row).map(x=>x.field),["Headline","Headline","Summary","Summary"]);
          assert.deepEqual(taskEvidence({headline:"AI app, code, video, document, images",atHomeUse:"OCR and code generation"}),[]);
          for (const [tag,id] of [["image-to-text","vision"],["image-text-to-text","vision"],["visual-question-answering","vision"],
                                  ["document-question-answering","document"],["text-to-video","video"],["image-to-video","video"],["image-text-to-video","video"]]) {
            const item={headline:"Synthetic catalog row",sourceName:"Hugging Face: Trending GGUF",sourceUrl:"https://huggingface.co/synthetic/model",notes:"task tag: "+tag};
            assert.deepEqual(taskEvidence(item),[{id,term:tag,field:"Catalog task tag"}],tag);
            assert.deepEqual(taskEvidence({...item,sourceName:"Unrelated publisher"}),[]);
            assert.deepEqual(taskEvidence({...item,sourceUrl:"https://other.test/model"}),[]);
          }
          assert.deepEqual(taskEvidence({headline:"Synthetic catalog row",sourceName:"Hugging Face: Trending GGUF",sourceUrl:"https://huggingface.co/synthetic/model",notes:"task tag: text-generation-extra"}),[]);
          assert.deepEqual(taskEvidence({headline:"Video-text-to-text",summary:"Video classification and document retrieval"}).map(x=>x.id),["rag"]);
          state.findings=[
            {...row,id:"a",access:"Laptop | Code"},
            {id:"b",headline:"Video generation",access:"Phone | No-code"},
            {id:"c",headline:"Image captioning",access:"Laptop | Code"}
          ];
          Object.assign(state.filters,{task:"vision",access:"Laptop"});
          const out=selectRadarRows(state.findings,"");
          assert.deepEqual(out.matches.map(x=>x.id),["a","c"]);
          assert.equal(out.taskCounts.get("video"),1);
          assert.equal(out.taskCounts.get("coding"),1);
          assert.equal(out.taskCounts.get("document"),1);
          assert.deepEqual(parseViewHash(makeSharedFragment("radar",{task:"document",access:"Laptop"})).shared,{task:"document",access:"Laptop"});
          assert.match(taskDetails(row),/not verified capability/);
        """)
