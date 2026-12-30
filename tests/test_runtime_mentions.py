"""Source-stated ecosystem mentions are discoverable leads, never capabilities."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class RuntimeMentions(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_only_headline_and_saved_summary_are_evidence(self):
        self.check("""
            const item={headline:"New MLX release for Apple silicon",summary:"GGUF weights and llama.cpp example",
              atHomeUse:"Try Android with CUDA and Ollama",notes:"WebGPU",sourceName:"Windows"};
            const matches=sourceMentions(item);
            assert.deepEqual(matches.map(m=>m.id),["apple","gguf","llamacpp"]);
            assert.deepEqual(matches.map(m=>m.field),["Headline","Summary","Summary"]);
            assert.deepEqual(matches.map(m=>m.term),["MLX","GGUF","llama.cpp"]);
            assert.deepEqual(sourceMentions({headline:"No explicit details",atHomeUse:"MLX",notes:"GGUF"}),[]);
        """)

    def test_negation_comparison_and_question_are_mentions_not_support(self):
        self.check("""
            const item={headline:"Does it run on macOS?",summary:"No iOS support; compared with Ollama Cloud."};
            assert.deepEqual(sourceMentions(item).map(x=>x.id),["apple","ios","ollama"]);
            const detail=mentionDetails(item);
            assert.match(detail,/Source mentions/);
            assert.match(detail,/not verified compatibility/i);
            assert.match(detail,/iOS/);
            assert.match(detail,/Summary/);
            assert.doesNotMatch(detail,/Works on|Supported devices|Runs locally/);
        """)

    def test_whole_terms_and_conservative_platform_matching(self):
        self.check("""
            assert.deepEqual(sourceMentions({headline:"Cisco IOS, windows of time, MLXtra, GGUFish, Androidish, linuxoid, ollamatic, llama.cppish"}),[]);
            assert.deepEqual(sourceMentions({headline:"iPhone and iPadOS, Android, Windows, Linux, WebGPU, ONNX, CUDA"}).map(x=>x.id),
              ["ios","android","windows","linux","onnx","webgpu","cuda"]);
            assert.deepEqual(sourceMentions({headline:null,summary:{}}),[]);
        """)

    def test_prospective_counts_follow_other_filters_excluding_only_mention(self):
        self.check("""
            state.asOf = Date.parse("2026-11-04T12:00:00Z");
            const rows=[
              {id:"1",headline:"MLX local agent",date:"2026-11-04",category:"Agents",access:"Laptop | Code",priority:"High"},
              {id:"2",headline:"GGUF local agent",date:"2026-11-04",category:"Agents",access:"Laptop | Code",priority:"High"},
              {id:"3",headline:"Ollama local agent",date:"2026-10-01",category:"Agents",access:"Laptop | Code",priority:"High"},
              {id:"4",headline:"MLX local agent",date:"2026-11-04",category:"Agents",access:"Phone | Code",priority:"High"},
              {id:"5",headline:"MLX local agent",date:"2026-11-04",category:"Agents",access:"Laptop | No-code",priority:"High"},
              {id:"6",headline:"Local agent without runtime",date:"2026-11-04",category:"Agents",access:"Laptop | Code",priority:"High"},
              {id:"7",headline:"Ollama local agent",date:"2026-11-04",category:"Other",access:"Laptop | Code",priority:"High"}
            ];
            Object.assign(state.filters,{access:"Laptop",barrier:"Code",category:"Agents",period:"7",search:"agent",mention:"apple"});
            const selected=selectRadarRows(rows,"");
            assert.deepEqual(selected.matches.map(x=>x.id),["1"]);
            assert.equal(selected.counts.get("apple"),1);
            assert.equal(selected.counts.get("gguf"),1);
            assert.equal(selected.counts.get("ollama"),0);
            assert.equal(selected.any,2);
            assert.equal(selected.total,3);
            assert.ok(isFilteringRadar());
            state.filters.mention="any";
            assert.deepEqual(selectRadarRows(rows,"").matches.map(x=>x.id),["1","2"]);
            state.filters.mention="";
            assert.deepEqual(selectRadarRows(rows,"").matches.map(x=>x.id),["1","2","6"]);
        """)

    def test_mentions_are_quoted_safely_and_no_card_noise_when_unfiltered(self):
        self.check("""
            const item={headline:"<img src=x> MLX",summary:"<script>GGUF</script>",priority:"High",score:4,breakdown:{}};
            const detail=mentionDetails(item);
            assert.doesNotMatch(detail,/<img|<script/);
            assert.match(detail,/MLX/);
            assert.match(detail,/GGUF/);
            assert.equal(activeMentionNote(item),"");
            state.filters.mention="gguf";
            assert.match(activeMentionNote(item),/Source mentions.*GGUF/);
            assert.doesNotMatch(activeMentionNote(item),/MLX/);
        """)

    def test_detail_shortcuts_name_the_group_not_a_compatibility_claim(self):
        self.check("""
            const html=mentionActions({headline:"MLX build",summary:"Not GGUF"});
            assert.match(html,/data-mention-jump="apple"/);
            assert.ok(html.includes("Find all Apple silicon / Mac / MLX mentions"));
            assert.match(html,/data-mention-jump="gguf"/);
            assert.doesNotMatch(html,/data-mention-jump="ios"/);
            assert.equal(mentionActions({headline:"No platform named"}),"");
        """)

    def test_removing_only_mention_preserves_other_filters(self):
        self.check("""
            Object.assign(state.filters,{category:"Agents",period:"30",mention:"onnx",access:"Laptop",search:"local"});
            els.mentionFilter={value:"onnx"};
            let rendered=0;
            renderFilteredViews=()=>{rendered++};
            clearMention();
            assert.equal(state.filters.mention,"");
            assert.equal(state.filters.category,"Agents");
            assert.equal(state.filters.period,"30");
            assert.equal(state.filters.access,"Laptop");
            assert.equal(state.filters.search,"local");
            assert.equal(els.mentionFilter.value,"");
            assert.equal(rendered,1);
        """)

    def test_evidence_cache_reuses_source_text_but_never_serves_changed_text(self):
        self.check("""
            const item={headline:"MLX release",summary:"GGUF files"};
            const first=sourceMentions(item);
            assert.equal(sourceMentions(item),first);
            item.summary="Ollama integration";
            const second=sourceMentions(item);
            assert.notEqual(second,first);
            assert.deepEqual(second.map(x=>x.id),["apple","ollama"]);
            assert.equal(sourceMentions(item),second);
            assert.deepEqual(sourceMentions({...item,headline:"Different title"}).map(x=>x.id),["ollama"]);
        """)
