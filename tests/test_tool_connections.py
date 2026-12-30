"""Local tool pairings are exact documented relationships, not keyword matches."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class DocumentedToolConnections(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_scoped_forward_reverse_connections_require_both_curated_tools(self):
        self.check("""
          const anything={id:"anythingllm",name:"AnythingLLM"},ollama={id:"ollama",name:"Ollama"},
            lm={id:"lm-studio",name:"LM Studio"},llm={id:"llm-cli",name:"LLM CLI"};
          state.tools=[anything,ollama,lm,llm,{id:"other",name:"Ollama"}];
          assert.deepEqual(toolConnectionRows(anything).map(x=>x.target.id),["ollama","lm-studio"]);
          assert.deepEqual(toolConnectionRows(llm).map(x=>x.target.id),["ollama","lm-studio"]);
          assert.deepEqual(toolConnectionRows(ollama).map(x=>x.target.id),["anythingllm","llm-cli"]);
          assert.equal(toolConnectionRows({id:"other",name:"Ollama"}).length,0);
          assert.equal(toolConnectionRows({id:"open-interpreter-rust"}).length,0);
          const html=toolConnectionMarkup(anything);
          assert.match(html,/data-tool-related="ollama"/);
          assert.match(html,/data-tool-connection-guide="anythingllm:ollama"/);
          assert.match(html,/https:\\/\\/docs.anythingllm.com\\/setup\\/llm-configuration\\/local\\/ollama/);
          assert.match(html,/separate|configured/i);
          assert.match(html,/setup required|not verified/i);
          state.tools=[anything,ollama];assert.deepEqual(toolConnectionRows(anything).map(x=>x.target.id),["ollama"]);
          assert.doesNotMatch(toolConnectionMarkup(anything),/data-tool-related="lm-studio"/);
          state.tools=[anything];assert.equal(toolConnectionMarkup(anything),"");
        """)

    def test_related_jump_clears_only_incompatible_current_filters(self):
        self.check("""
          const ollama={id:"ollama",category:"Local models",access:"Laptop | Low-code | Runs locally"};
          const lm={id:"lm-studio",category:"Local models",access:"Laptop | No-code | Runs locally"};
          assert.deepEqual(relatedToolFilters(ollama,"category:Document AI","effort:no-code"),{filter:"",access:"",query:""});
          assert.deepEqual(relatedToolFilters(ollama,"mode:local","effort:no-code"),{filter:"mode:local",access:"",query:""});
          assert.deepEqual(relatedToolFilters(lm,"mode:local","effort:no-code"),{filter:"mode:local",access:"effort:no-code",query:""});
          assert.deepEqual(relatedToolFilters(lm,"category:Document AI","device:laptop"),{filter:"",access:"device:laptop",query:""});
        """)

    def test_omlx_documented_provider_link_requires_both_tools(self):
        self.check("""
          const anything={id:"anythingllm",name:"AnythingLLM"},omlx={id:"omlx",name:"oMLX"};
          state.tools=[anything,omlx,{id:"other",name:"oMLX"}];
          assert.deepEqual(toolConnectionRows(anything).map(x=>x.target.id),["omlx"]);
          assert.deepEqual(toolConnectionRows(omlx).map(x=>x.target.id),["anythingllm"]);
          const html=toolConnectionMarkup(omlx);
          assert.match(html,/data-tool-related="anythingllm"/);
          assert.match(html,/https:\/\/docs.anythingllm.com\/setup\/llm-configuration\/local\/omlx/);
          assert.match(html,/MLX model/);
          assert.equal(toolConnectionRows({id:"other"}).length,0);
          state.tools=[omlx];assert.equal(toolConnectionMarkup(omlx),"");
        """)
