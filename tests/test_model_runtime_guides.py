"""Model families are explicit setup leads, not device fit guarantees."""
import json
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard

class RuntimeGuides(unittest.TestCase):
    def test_litert_server_default_and_version_requirements(self):
        rows={r["tool_id"]:r for r in load_tools(Path(__file__).resolve().parents[1]/"config/foundational_tools.json")}
        self.assertIn("litert-lm",rows)
        text=rows["litert-lm"]["why_foundational"]
        for term in (".litertlm","0.0.0.0","127.0.0.1","3.11","v0.21.0","authentication"):
            self.assertIn(term,text)
        gallery=rows["google-ai-edge-gallery"]["why_foundational"]
        self.assertIn("1.0.25",gallery);self.assertIn("1.0.19",gallery)
        self.assertIn("analytics",gallery.lower())
        self.assertIn("https://apps.apple.com/us/app/google-ai-edge-gallery/id6749645337",gallery)

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class RuntimeGuideUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check
    def test_explicit_format_filter_and_mobile_roles(self):
        rows=[{"id":t["tool_id"],"name":t["tool_name"],"access":t["accessibility"]} for t in load_tools(Path(__file__).resolve().parents[1]/"config/foundational_tools.json")]
        self.check(f"state.tools={json.dumps(rows)};"+r"""
          assert.deepEqual(selectToolRows(state.tools,"workflow:mobile-ai","model:gguf").map(t=>t.id),["pocketpal"]);
          assert.deepEqual(selectToolRows(state.tools,"workflow:mobile-ai","model:mlx").map(t=>t.id),["locally-ai"]);
          assert.deepEqual(selectToolRows(state.tools,"workflow:mobile-ai","model:litertlm").map(t=>t.id),["google-ai-edge-gallery"]);
          assert.deepEqual(selectToolRows(state.tools,"workflow:model-serving","model:litertlm").map(t=>t.id),["litert-lm"]);
          assert.equal(matchesToolAccess({id:"other",name:"MLX GGUF",access:"Laptop",why:"GGUF MLX .litertlm"},"model:mlx"),false);
          assert.equal(matchesToolAccess(exactTool("bionic-ios"),"model:gguf"),false);
          assert.deepEqual(parseViewHash(makeSharedFragment("tools",{filter:"workflow:mobile-ai",access:"model:litertlm"})).shared,{filter:"workflow:mobile-ai",access:"model:litertlm"});
          assert.match(toolCard(exactTool("locally-ai")),/MLX models/);
        """)
    def test_runtime_relation_not_release_or_network_integration(self):
        self.check(r"""
          const gallery={id:"google-ai-edge-gallery",name:"Google AI Edge Gallery"},engine={id:"litert-lm",name:"LiteRT-LM"};
          state.tools=[gallery,engine];state.sources=[];
          assert.match(toolImplementationMarkup(gallery),/model runtime/i);
          assert.match(toolImplementationMarkup(gallery),/data-tool-related="litert-lm"/);
          assert.match(toolImplementationMarkup(engine),/data-tool-related="google-ai-edge-gallery"/);
          assert.match(toolCompareFields(gallery).find(x=>x[0]==="Related model runtime")[1],/model runtime/i);
          assert.equal(toolConnectionRows(gallery).length,0);
          assert.equal(toolReleasePreview(gallery),null);
          assert.equal(toolReleasePreview(engine),null);
          assert.equal(toolNewsPreview(engine).query,'"LiteRT-LM"');
          state.toolFilter="workflow:mobile-ai";
          assert.match(buildWorkflowChecklist().text,/Related model runtime: LiteRT-LM/);
          assert.match(buildWorkflowChecklist().text,/outside visible guides/);
          state.tools.push({...engine});assert.equal(toolImplementationMarkup(gallery),"");
          assert.doesNotMatch(buildWorkflowChecklist().text,/Related model runtime: LiteRT-LM/);
        """)
