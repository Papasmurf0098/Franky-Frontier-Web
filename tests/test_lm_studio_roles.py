"""LM Studio GUI, daemon and CLI are distinct official tools."""
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard


class LMStudioRoleConfig(unittest.TestCase):
    def test_distinct_tool_ids_roles_references_and_lifecycle(self):
        rows={t["tool_id"]:t for t in load_tools(Path(__file__).resolve().parents[1]/"config/foundational_tools.json")}
        desktop=rows["lm-studio"]
        daemon=rows["llmster"]
        cli=rows["lm-studio-cli"]
        self.assertIn("No-code",desktop["accessibility"])
        self.assertIn("headless",daemon["core_use_case"])
        self.assertIn("Code",daemon["accessibility"])
        self.assertIn("Code",cli["accessibility"])
        for word in ["standalone","daemon down","authentication","localhost","network"]:
            self.assertIn(word,daemon["why_foundational"])
        for word in ["not an inference engine","load","unload","TTL","estimate","server stop","daemon down","logs"]:
            self.assertIn(word,cli["why_foundational"])
        self.assertIn("https://lmstudio.ai/docs/app/basics/lmstudio-vs-llmster-vs-lms",desktop["why_foundational"])
        self.assertIn("https://lmstudio.ai/docs/developer/core/headless",daemon["why_foundational"])
        self.assertIn("https://lmstudio.ai/docs/cli/local-models/load",cli["why_foundational"])


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class LMStudioRoleUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_role_order_search_and_distinct_reference_routes(self):
        self.check(r"""
          const gui={id:"lm-studio",name:"LM Studio",access:"Laptop | No-code | Runs locally"},
            daemon={id:"llmster",name:"llmster",access:"Laptop | Code | Runs locally"},
            cli={id:"lm-studio-cli",name:"lms (LM Studio CLI)",access:"Laptop | Code | Runs locally"};
          state.tools=[gui,daemon,cli,{id:"ollama",name:"Ollama",access:"Laptop | Low-code | Runs locally"}];
          const filter="workflow:model-serving";
          assert.deepEqual(selectToolRows(state.tools,filter).map(t=>t.id),["ollama","lm-studio","llmster","lm-studio-cli"]);
          assert.deepEqual(selectToolRows(state.tools,filter,"effort:code").map(t=>t.id),["llmster","lm-studio-cli"]);
          assert.match(workflowRole(cli,filter),/control|manage/i);
          assert.deepEqual(selectToolRows(state.tools,filter,"","llmster").map(t=>t.id),["llmster"]);
          for(const tool of [gui,daemon,cli]){
            assert.deepEqual(parseViewHash(makeSharedFragment("tools",{filter:"id:"+tool.id})).shared,{filter:"id:"+tool.id});
            assert.equal(TOOL_RELEASE_SOURCES.has(tool.id),tool.id==="lm-studio");
          }
          assert.equal(TOOL_NEWS_TERMS.get(cli.id),"LM Studio CLI");
        """)

    def test_documented_control_relations_are_reciprocal_not_inferred_provider_connections(self):
        self.check(r"""
          const gui={id:"lm-studio",name:"LM Studio"},daemon={id:"llmster",name:"llmster"},cli={id:"lm-studio-cli",name:"lms (LM Studio CLI)"};
          state.tools=[gui,daemon,cli];
          assert.deepEqual(toolConnectionRows(cli).map(x=>x.target.id),["lm-studio","llmster"]);
          assert.deepEqual(toolConnectionRows(gui).map(x=>x.target.id),["lm-studio-cli"]);
          assert.deepEqual(toolConnectionRows(daemon).map(x=>x.target.id),["lm-studio-cli"]);
          assert.match(toolConnectionMarkup(cli),/not an inference engine/i);
          state.toolFilter="workflow:model-serving";
          const copy=buildWorkflowChecklist();
          assert.equal(copy.count,3);assert.match(copy.text,/lms \(LM Studio CLI\) → llmster/);
          assert.match(copy.text,/lms \(LM Studio CLI\) → LM Studio/);
          state.tools.push({...daemon});
          assert.deepEqual(toolConnectionRows(cli).map(x=>x.target.id),["lm-studio"]);
        """)
