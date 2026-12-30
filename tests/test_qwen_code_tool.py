"""Qwen Code is a client with scoped documented local provider options."""
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard

class QwenCodeToolConfig(unittest.TestCase):
    def test_conditional_local_client_scope(self):
        tool=next(x for x in load_tools(Path(__file__).resolve().parents[1]/"config"/"foundational_tools.json") if x["tool_id"]=="qwen-code")
        self.assertEqual(tool["category"],"Agent tools")
        self.assertEqual(tool["accessibility"],"Laptop | Code | Runs locally")
        self.assertIn("local server",tool["why_foundational"])
        self.assertIn("https://github.com/QwenLM/qwen-code",tool["why_foundational"])
        self.assertIn("permission",tool["why_foundational"])

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class QwenCodeToolUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_source_and_two_documented_local_connections(self):
        self.check(r"""
          const tool={id:"qwen-code",name:"Qwen Code",category:"Agent tools",access:"Laptop | Code | Runs locally"};
          state.tools=[tool,{id:"ollama",name:"Ollama"},{id:"lm-studio",name:"LM Studio"},{id:"omlx",name:"oMLX"},{id:"qwen-model",name:"Qwen"}];
          state.sources=[{name:"Qwen Code Releases",retained_wire_count:3}];
          state.headlines=[{sourceName:"Qwen Code Releases"},{sourceName:"Qwen Model Releases"}];
          assert.deepEqual(toolReleasePreview(tool),{source:"Qwen Code Releases",wire:1,retained:3});
          assert.equal(toolNewsPreview(tool).query,'"Qwen Code"');
          assert.equal(releaseGuideForSource("Qwen Code Releases").id,"qwen-code");
          assert.equal(releaseGuideForSource("Qwen Model Releases"),null);
          assert.equal(wireEventType({sourceName:"Qwen Code Releases"}),"release");
          assert.equal(wireEventType({sourceName:"Qwen Model Releases"}),"other");
          assert.deepEqual(toolConnectionRows(tool).map(x=>x.target.id),["ollama","lm-studio"]);
          assert.deepEqual(toolConnectionRows(state.tools[1]).map(x=>x.target.id),["qwen-code"]);
          assert.equal(toolConnectionRows(state.tools[3]).length,0);
          assert.match(toolConnectionMarkup(tool),/model-providers/);
          assert.match(toolConnectionMarkup(tool),/compatible|local server/);
        """)
