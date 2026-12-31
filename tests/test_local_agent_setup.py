"""Local engines and agent clients are distinct, sourced, and scoped."""
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard

class LocalAgentSetupConfig(unittest.TestCase):
    def test_exact_preview_and_pair_programmer_caveats(self):
        rows={t["tool_id"]:t for t in load_tools(Path(__file__).resolve().parents[1]/"config/foundational_tools.json")}
        jan=rows["jan-agent"]
        self.assertIn("Preview",jan["accessibility"])
        for text in ["agent-nightly","no inference engine","--safe","--sandbox","auto-approves","MCP","https://docs.jan.ai/agent/providers"]:
            self.assertIn(text,jan["why_foundational"])
        aider=rows["aider"]
        for text in ["auto-commits","weak model","analytics","https://aider.chat/docs/llms/ollama.html","https://aider.chat/docs/llms/lm-studio.html"]:
            self.assertIn(text,aider["why_foundational"])
        for id,url in [
          ("ollama","https://docs.ollama.com/faq"),("lm-studio","https://lmstudio.ai/docs/developer/core/authentication"),
          ("llama-cpp","https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md"),
          ("mlx-lm","https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/SERVER.md")]:
            self.assertIn(url,rows[id]["why_foundational"])
        self.assertIn("no API key",rows["ollama"]["why_foundational"])
        self.assertIn("does not require authentication",rows["lm-studio"]["why_foundational"])

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class LocalAgentSetupUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_engine_workflow_and_preview_filter_roundtrip(self):
        self.check(r"""
          state.tools=[
            {id:"jan-agent",name:"Jan Agent",access:"Laptop | Code | Runs locally | Preview/nightly"},
            {id:"jan-desktop",name:"Jan Desktop",access:"Laptop | No-code | Runs locally"},
            {id:"aider",name:"Aider",access:"Laptop | Code | Runs locally"},
            {id:"ollama",name:"Ollama",access:"Laptop | Low-code | Runs locally"},
            {id:"lm-studio",name:"LM Studio",access:"Laptop | No-code | Runs locally"},
            {id:"omlx",name:"oMLX",access:"Laptop | Apple Silicon-focused"},
            {id:"llama-cpp",name:"llama.cpp",access:"Laptop | Code"},
            {id:"mlx-lm",name:"MLX-LM",access:"Laptop | Apple Silicon-focused"},
            {id:"fake",name:"Local model server",access:"Laptop | Runs locally"}];
          const engine="workflow:model-serving";
          assert.deepEqual(selectToolRows(state.tools,engine).map(t=>t.id),["ollama","lm-studio","jan-desktop","llama-cpp","omlx","mlx-lm"]);
          assert.deepEqual(selectToolRows(state.tools,engine,"platform:apple-silicon").map(t=>t.id),["omlx","mlx-lm"]);
          const agent="workflow:agents";
          assert.deepEqual(selectToolRows(state.tools,agent,"stage:preview").map(t=>t.id),["jan-agent"]);
          assert.equal(selectToolRows(state.tools,agent).length,2);
          assert.match(workflowRole(state.tools[0],agent),/preview/i);
          assert.deepEqual(parseViewHash(makeSharedFragment("tools",{filter:agent,access:"stage:preview"})).shared,{filter:agent,access:"stage:preview"});
          assert.match(toolAccessChoices(state.tools,agent).find(x=>x[1]==="stage:preview")[0],/1/);
          for(const id of ["jan-agent","aider"])assert.equal(TOOL_RELEASE_SOURCES.has(id),false);
        """)

    def test_exact_agent_connections_and_workflow_export_scope(self):
        self.check(r"""
          const jan={id:"jan-agent",name:"Jan Agent"},desktop={id:"jan-desktop",name:"Jan Desktop"},aider={id:"aider",name:"Aider"},ollama={id:"ollama",name:"Ollama"},lm={id:"lm-studio",name:"LM Studio"};
          state.tools=[jan,desktop,aider,ollama,lm];
          assert.deepEqual(toolConnectionRows(jan).map(t=>t.target.id),["jan-desktop"]);
          assert.deepEqual(toolConnectionRows(aider).map(t=>t.target.id),["ollama","lm-studio"]);
          state.toolFilter="workflow:agents";
          const out=buildWorkflowChecklist();
          assert.equal(out.count,2);
          assert.match(out.text,/Jan Agent → Jan Desktop/);
          assert.match(out.text,/Aider → Ollama/);
          assert.match(out.text,/Aider → LM Studio/);
          assert.match(out.text,/outside visible guides/);
          assert.doesNotMatch(out.text,/\[ \] Jan Desktop/);
          state.tools.push({...desktop});
          assert.equal(toolConnectionRows(jan).length,0);
          assert.doesNotMatch(buildWorkflowChecklist().text,/Jan Agent → Jan Desktop/);
        """)

    def test_documentation_search_only_valid_labels_and_rank_after_name(self):
        self.check(r"""
          const a={id:"a",name:"General",officialUrl:"https://x.test",references:[{label:"Server authentication",url:"https://x.test/secret-slug"}]};
          const b={id:"b",name:"Server Authentication",officialUrl:"https://x.test/b"};
          const c={id:"c",name:"Wrong",officialUrl:"https://x.test/c",references:[{label:"Server authentication",url:"javascript:alert(1)"}]};
          state.tools=[a,b,c];
          assert.deepEqual(selectToolRows(state.tools,"","",'"server authentication"').map(t=>t.id),["b","a"]);
          assert.deepEqual(selectToolRows(state.tools,"","","secret-slug"),[]);
          assert.equal(matchesToolQuery(a,'"authentication server"'),false);
          assert.equal(matchesToolQuery(c,"authentication"),false);
        """)
