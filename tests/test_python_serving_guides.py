"""Separate coding clients and Python/Mac inference engines by documented scope."""
import json
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard

BASE=Path(__file__).resolve().parents[1]

class PythonServingConfig(unittest.TestCase):
    def test_new_guide_boundaries_and_setup_references(self):
        rows={t["tool_id"]:t for t in load_tools(BASE/"config/foundational_tools.json")}
        self.assertEqual(len(rows),49)
        claude=rows["claude-code"]
        self.assertNotIn("Runs locally",claude["accessibility"])
        self.assertIn("Hosted model provider",claude["accessibility"])
        for term in ("free claude.ai plan","permissions","Bash sandbox","provider"):
            self.assertIn(term,claude["why_foundational"])
        transformers=rows["transformers-python"]
        for term in ("PyTorch MPS","Runs locally"):
            self.assertIn(term,transformers["accessibility"])
        for term in ("Transformers.js","local_files_only","trust_remote_code","safetensors"):
            self.assertIn(term,transformers["why_foundational"])
        self.assertNotIn("Apple Silicon-focused",rows["vllm"]["accessibility"])
        self.assertIn("macOS 15",rows["vllm-metal"]["why_foundational"])
        self.assertIn("Apple Silicon-focused",rows["vllm-metal"]["accessibility"])
        self.assertIn("MLX models",rows["vllm-metal"]["accessibility"])
        self.assertIn("third-party",rows["vllm"]["why_foundational"])

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class PythonServingUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_new_filters_workflows_and_exact_separate_relations(self):
        rows=[{"id":t["tool_id"],"name":t["tool_name"],"access":t["accessibility"]} for t in load_tools(BASE/"config/foundational_tools.json")]
        self.check("state.tools="+json.dumps(rows)+";"+r"""
          assert.deepEqual(selectToolRows(state.tools,"mode:local","runtime:pytorch-mps").map(t=>t.id),["transformers-python"]);
          assert.equal(localCapableTool(exactTool("claude-code")),false);
          assert.ok(selectToolRows(state.tools,"","execution:hosted-model").some(t=>t.id==="claude-code"));
          assert.equal(selectToolRows(state.tools,"workflow:agents").some(t=>t.id==="claude-code"),false);
          assert.deepEqual(selectToolRows(state.tools,"workflow:python-models").map(t=>t.id),["hugging-face","transformers-python","mlx-lm","mlx-vlm"]);
          assert.ok(selectToolRows(state.tools,"workflow:model-serving","platform:apple-silicon").some(t=>t.id==="vllm-metal"));
          assert.equal(toolImplementation(exactTool("transformers-python")).target.id,"transformers-js");
          assert.match(toolImplementationMarkup(exactTool("transformers-js")),/data-tool-related="transformers-python"/);
          assert.match(toolImplementationMarkup(exactTool("transformers-js")),/data-tool-related="onnx-runtime-web"/);
          assert.equal(toolImplementation(exactTool("vllm")).target.id,"vllm-metal");
          assert.equal(toolImplementation(exactTool("vllm-metal")).target.id,"vllm");
          assert.equal(toolImplementation(exactTool("claude-code")).target.id,"claude");
          assert.equal(parseViewHash(makeSharedFragment("tools",{filter:"workflow:python-models",access:"runtime:pytorch-mps"})).shared.access,"runtime:pytorch-mps");
        """)

    def test_exact_release_channels_do_not_conflate_core_plugin_or_proto(self):
        self.check(r"""
          state.tools=[{id:"claude-code",name:"Claude Code"},{id:"claude",name:"Claude"},
            {id:"transformers-python",name:"Transformers (Python)"},{id:"transformers-js",name:"Transformers.js"},
            {id:"vllm",name:"vLLM"},{id:"vllm-metal",name:"vLLM Metal"}];
          state.sources=[
            {name:"Claude Code Releases",url:"https://github.com/anthropics/claude-code/releases.atom"},
            {name:"Transformers Releases",url:"https://github.com/huggingface/transformers/releases.atom"},
            {name:"vLLM Releases",url:"https://github.com/vllm-project/vllm/releases.atom",retained_wire_count:3}];
          const c={sourceName:"Claude Code Releases",url:"https://github.com/anthropics/claude-code/releases/tag/v2.1.358",headline:"2.1.358"};
          const t={sourceName:"Transformers Releases",url:"https://github.com/huggingface/transformers/releases/tag/v5.27.1",headline:"5.27.1"};
          const core={sourceName:"vLLM Releases",url:"https://github.com/vllm-project/vllm/releases/tag/v0.36.0",headline:"0.36.0"};
          const proto={sourceName:"vLLM Releases",url:"https://github.com/vllm-project/vllm/releases/tag/proto-v0.7.0",headline:"vllm-proto 0.7.0"};
          for(const [item,id] of [[c,"claude-code"],[t,"transformers-python"],[core,"vllm"]])
            assert.deepEqual(directGuideReferences(item).map(r=>[r.id,r.officialRelease]),[[id,true]]);
          assert.equal(directGuideReferences(proto).length,0);
          assert.equal(directGuideReferences({...core,sourceName:"Other",headline:"vllm-proto"}).length,0);
          assert.deepEqual(directGuideReferences({url:"https://example.test/js",headline:"Hugging Face Transformers.js"}).map(r=>r.id),["transformers-js"]);
          assert.deepEqual(directGuideReferences({url:"https://example.test/metal",headline:"vLLM-Metal offers local inference"}).map(r=>r.id),["vllm-metal"]);
          assert.equal(releaseGuideForSource("vLLM Releases").id,"vllm");
          assert.equal(toolReleasePreview(exactTool("vllm-metal")),null);
          state.headlines=[proto,core];
          const guide=exactTool("vllm");
          assert.equal(toolReleaseLead(guide).item,core);
          assert.equal(toolReleasePreview(guide).wire,2);
          assert.equal(toolReleasePreview(guide).exactWire,1);
          assert.equal(toolReleasePreview(guide).exactRetained,null);
          assert.match(toolCard(guide),/Exact core release records.*1 latest/s);
          assert.match(toolCard(guide),/Browse exact core releases/);
          state.wireAll=[proto,core,{...core,url:"https://github.com/vllm-project/vllm/releases/tag/v0.35.0"}];
          assert.equal(toolReleasePreview(guide).exactRetained,2);
          assert.equal(parseViewHash(toolCoreReleaseRoute(guide)).shared.guide,"release");
          assert.equal(parseViewHash(toolCoreReleaseRoute(guide)).shared.source,"vLLM Releases");
        """)
