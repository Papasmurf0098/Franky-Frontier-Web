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
