"""Transient tool comparison preserves stable IDs and qualified curated evidence."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class ToolComparison(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_selection_is_limited_unique_exact_and_independent_of_filters(self):
        self.check("""
          const rows=["ollama","lm-studio","llama-cpp","mlx-vlm"].map(id=>({id,name:id}));
          state.tools=rows;state.toolFilter="category:Speech";state.toolQuery="private query";
          state.compareKeys=["unrelated"];
          assert.equal(toggleToolCompare("ollama"),false);
          state.toolCompareMode=true;
          assert.equal(toggleToolCompare("ollama"),true);
          assert.equal(toggleToolCompare("lm-studio"),true);
          assert.equal(toggleToolCompare("llama-cpp"),true);
          assert.equal(toggleToolCompare("mlx-vlm"),false);
          assert.match(state.toolCompareNotice,/remove one/i);
          assert.deepEqual(state.toolCompareIds,["ollama","lm-studio","llama-cpp"]);
          assert.equal(toolComparisonRows().filter(x=>x.tool).length,3);
          state.tools=[rows[0],rows[1],rows[1],rows[3]];
          assert.deepEqual(toolComparisonRows().map(x=>[x.id,Boolean(x.tool)]),[["ollama",true],["lm-studio",false],["llama-cpp",false]]);
          assert.equal(toggleToolCompare("lm-studio"),true);
          assert.equal(toggleToolCompare("mlx-vlm"),true);
          assert.equal(toggleToolCompare("bad/id"),false);
          assert.equal(state.toolFilter,"category:Speech");
          assert.equal(state.toolQuery,"private query");
          assert.deepEqual(state.compareKeys,["unrelated"]);
        """)

    def test_comparison_rendering_uses_qualified_safe_current_edition_evidence(self):
        self.check(r"""
          const source={name:"Ollama Releases",retained_wire_count:4};
          const ollama={id:"ollama",name:"<Ollama>",category:"Local models",useCase:"Run models",access:"Laptop | Low-code | Runs locally",
            why:"<script>Review model fit and memory",officialUrl:"https://ollama.com/"};
          const anything={id:"anythingllm",name:"AnythingLLM"};
          state.tools=[ollama,anything];state.sources=[source];state.headlines=[];state.wireAll=null;
          state.toolCompareMode=true;state.toolCompareIds=["ollama"];
          const button=toolCompareButtons(ollama);
          assert.match(button,/aria-pressed="true"/);assert.match(button,/data-tool-compare="ollama"/);assert.doesNotMatch(button,/<Ollama>/);
          const html=toolCompareCard({id:"ollama",tool:ollama});
          assert.match(html,/Run models/);assert.match(html,/4 retained/);assert.match(html,/AnythingLLM/);
          assert.match(html,/Review model fit/);assert.match(html,/https:\/\/ollama.com\//);
          assert.doesNotMatch(html,/<script>|<Ollama>/);
          assert.match(toolCompareCard({id:"missing",tool:null}),/not on this edition/);
          assert.doesNotMatch(toolCompareCard({id:"malformed",tool:{id:"malformed",name:"Bad",officialUrl:"javascript:alert(1)"}}),/javascript:alert/);
          state.toolCompareMode=false;assert.equal(toolCompareButtons(ollama),"");
        """)

    def test_comparison_link_roundtrip_is_bounded_and_omits_other_filters(self):
        self.check("""
          const data={compare:"ollama,mlx-lm,whisper-cpp"};
          const place=parseViewHash(makeSharedFragment("tools",data));
          assert.equal(place.sharePage,"tools");
          assert.deepEqual(place.shared,data);
          for(const value of ["ollama","ollama,ollama","a,b,c,d","a,b/evil","a,,b"]) {
            const h="#tools?v=1&compare="+encodeURIComponent(value);
            assert.equal(parseViewHash(h).invalidView,true,h);
          }
          assert.ok(parseViewHash("#tools?v=1&compare=a%2Cb&query=private").invalidView);
          assert.ok(parseViewHash("#radar?v=1&compare=a%2Cb").invalidView);
          state.toolQuery="private shelf text";state.toolFilter="mode:local";state.toolAccessFilter="device:laptop";
          state.toolCompareIds=["ollama","mlx-lm"];
          assert.deepEqual(currentSharedValues("tools"),{query:"private shelf text",filter:"mode:local",access:"device:laptop"});
        """)

    def test_copy_comparison_link_is_explicit_and_keeps_missing_ids(self):
        self.check("""
          const status={hidden:true,textContent:""},input={hidden:true,value:"",focus(){this.focused=true},select(){this.selected=true}};
          document.getElementById=id=>id==="toolsShareStatus"?status:input;
          global.window={location:{href:"https://example.test/repo/?tracking=x#tools"}};
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{}}});
          state.toolCompareIds=["ollama","not-on-shelf"];state.toolQuery="private query";state.toolCompareMode=true;
          (async()=>{
            await copySharedView("tools",{compare:state.toolCompareIds.join(",")});
            assert.match(status.textContent,/comparison link manually/i);
            assert(input.selected);
            assert.deepEqual(parseViewHash(new URL(input.value).hash).shared,{compare:"ollama,not-on-shelf"});
            assert.equal(input.value.includes("private"),false);
            assert.equal(state.toolQuery,"private query");
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_comparison_notes_are_bounded_current_evidence_not_search_or_inferred_fit(self):
        self.check(r"""
          const ollama={id:"ollama",name:"Ollama",category:"Local models",useCase:"Run models",access:"Laptop | Low-code | Runs locally",
            why:"<script>Memory varies\u0001 and offline setup is not guaranteed",officialUrl:"https://ollama.com/"};
          state.tools=[ollama,{id:"anythingllm",name:"AnythingLLM"}];
          state.sources=[{name:"Ollama Releases",retained_wire_count:4}];
          state.headlines=[];state.wireAll=null;
          state.toolCompareIds=["ollama","missing"];state.toolQuery="private search";
          const notes=buildToolComparisonNotes();
          assert.equal(notes.count,2);
          assert.match(notes.text,/curated tool comparison/i);
          assert.match(notes.text,/not.*benchmark/i);
          assert.match(notes.text,/Memory varies/);assert.match(notes.text,/4 retained/);
          assert.match(notes.text,/AnythingLLM/);
          assert.match(notes.text,/https:\/\/docs.anythingllm.com\//);
          assert.match(notes.text,/https:\/\/ollama.com\//);
          assert.match(notes.text,/missing: exact guide unavailable/i);
          assert.doesNotMatch(notes.text,/private search|<script>|\u0001/);
          state.toolCompareIds=["ollama"];
          assert.equal(buildToolComparisonNotes().count,0);
        """)

    def test_copy_tool_comparison_notes_has_selectable_fallback(self):
        self.check("""
          const status={hidden:true,textContent:""},field={hidden:true,value:"",focus(){this.focused=true},select(){this.selected=true}};
          document.getElementById=id=>id==="toolCompareNotesStatus"?status:field;
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{}}});
          state.tools=[{id:"a",name:"A"},{id:"b",name:"B"}];state.toolCompareIds=["a","b"];
          (async()=>{
            await copyToolComparisonNotes();
            assert.match(status.textContent,/manually/i);
            assert(field.selected);assert.match(field.value,/A/);assert.match(field.value,/B/);
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_delayed_copy_failure_does_not_restore_notes_for_old_selection(self):
        self.check("""
          const status={textContent:""},field={hidden:true,value:"",focus(){},select(){}},output={hidden:true};
          document.getElementById=id=>id==="toolCompareNotesStatus"?status:id==="toolCompareNotesText"?field:output;
          let reject;
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{writeText:()=>new Promise((_,r)=>reject=r)}}});
          state.tools=[{id:"a",name:"A"},{id:"b",name:"B"},{id:"c",name:"C"}];state.toolCompareIds=["a","b"];
          (async()=>{
            const copy=copyToolComparisonNotes();
            state.toolCompareIds=["a","c"];
            reject(new Error("Clipboard unavailable"));
            await copy;
            assert.equal(field.value,"");
            assert(field.hidden);
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_latest_release_lead_is_exact_source_scoped_and_does_not_infer_dates(self):
        self.check(r"""
          const tool={id:"ollama",name:"Ollama"};
          state.tools=[tool];state.sources=[{name:"Ollama Releases",retained_wire_count:3}];
          state.headlines=normalizeHeadlines([
            {url:"https://x.test/other",source_name:"Similar Ollama Releases",headline:"Other title",date:"2026-12-30"},
            {url:"https://x.test/older",source_name:"Ollama Releases",headline:"Earlier record",date:"2026-12-29"}
          ]);
          state.wireAll=null;
          let lead=toolReleaseLead(tool);
          assert.equal(lead.item.url,"https://x.test/older");assert.equal(lead.scope,"latest Wire");
          assert.match(toolReleaseLeadMarkup(tool),/Earlier record/);
          assert.match(toolReleaseLeadMarkup(tool),/not a verified latest version/i);
          state.wireAll=normalizeHeadlines([
            {url:"https://x.test/newer",source_name:"Ollama Releases",headline:"<script>Newly seen",captured_at:"2026-12-30T00:00:00Z"},
            {url:"https://x.test/older",source_name:"Ollama Releases",headline:"Earlier record",date:"2026-12-29"}
          ]);
          lead=toolReleaseLead(tool);
          assert.equal(lead.scope,"loaded retained Wire");assert.equal(lead.item.url,"https://x.test/newer");
          const markup=toolReleaseLeadMarkup(tool);
          assert.match(markup,/source event date unknown/i);assert.match(markup,/Seen/);assert.doesNotMatch(markup,/<script>/);
          assert.match(toolCompareFields(tool).find(x=>x[0]==="Most recent recorded release headline")[1],/Newly seen/);
          state.sources=[];assert.equal(toolReleaseLead(tool),null);
          assert.equal(toolReleaseLeadMarkup(tool),"");
        """)

    def test_ambiguous_curated_id_never_resolves_to_arbitrary_guide_or_connection(self):
        self.check("""
          const rows=[{id:"ollama",name:"First"},{id:"ollama",name:"Second"},{id:"anythingllm",name:"AnythingLLM"}];
          state.tools=rows;state.sources=[{name:"Ollama Releases"}];state.toolCompareMode=true;
          assert.equal(exactTool("ollama"),null);
          assert.deepEqual(selectToolRows(rows,"id:ollama"),[]);
          assert.match(toolFilterChoices(rows,"id:ollama").find(x=>x[1]==="id:ollama")[0],/ambiguous.*2/i);
          assert.equal(releaseGuideForSource("Ollama Releases"),null);
          assert.equal(configuredToolReleaseSource(rows[0]),"");
          assert.equal(toolNewsPreview(rows[0]),null);
          assert.equal(toolConnectionRows(rows[2]).length,0);
          assert.equal(toolCompareButtons(rows[0]),"");
          assert.doesNotMatch(toolCard(rows[0]),/data-tool-share=|data-tool-news=|data-tool-releases=/);
          assert.match(toolCard(rows[0]),/ambiguous tool ID/i);
          state.tools=[rows[0],rows[2]];
          assert.deepEqual(selectToolRows(state.tools,"id:ollama").map(x=>x.name),["First"]);
          assert.equal(releaseGuideForSource("Ollama Releases").name,"First");
          assert.equal(toolConnectionRows(rows[2]).length,1);
        """)
