"""Browser inference guides separate browser-managed models and model runtimes."""
import json
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard

class BrowserLocalConfig(unittest.TestCase):
    def test_distinct_browser_requirements_and_offline_boundary(self):
        rows={r["tool_id"]:r for r in load_tools(Path(__file__).resolve().parents[1]/"config/foundational_tools.json")}
        self.assertTrue({"webllm","chrome-built-in-ai","onnx-runtime-web","diffusers-js"} <= rows.keys())
        chrome=rows["chrome-built-in-ai"]["why_foundational"]
        for term in ("22 GB","16 GB","macOS 13","not iOS","availability()","cloud"):
            self.assertIn(term,chrome)
        transformers=rows["transformers-js"]["why_foundational"]
        for term in ("ONNX","allowRemoteModels","CDN","Node.js"):
            self.assertIn(term,transformers)
        self.assertIn("MLC",rows["webllm"]["why_foundational"])
        self.assertIn("cache",rows["webllm"]["why_foundational"].lower())
        self.assertIn("WASM",rows["onnx-runtime-web"]["why_foundational"])
        self.assertIn("Preview/nightly",rows["diffusers-js"]["accessibility"])
        self.assertIn("checkAvailability",rows["diffusers-js"]["why_foundational"])

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class BrowserLocalUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check
    def test_browser_workflow_and_explicit_model_labels(self):
        rows=[{"id":t["tool_id"],"name":t["tool_name"],"access":t["accessibility"]} for t in load_tools(Path(__file__).resolve().parents[1]/"config/foundational_tools.json")]
        self.check(f"state.tools={json.dumps(rows)};"+r"""
          const f="workflow:browser-ai",ids=["chrome-built-in-ai","webllm","transformers-js","onnx-runtime-web","diffusers-js"];
          assert.deepEqual(selectToolRows(state.tools,f,"device:browser").map(t=>t.id),ids);
          assert.equal(selectToolRows(state.tools,f,"device:phone").length,0);
          assert.deepEqual(selectToolRows(state.tools,f,"model:onnx").map(t=>t.id),["transformers-js","onnx-runtime-web"]);
          assert.deepEqual(selectToolRows(state.tools,f,"model:mlc").map(t=>t.id),["webllm"]);
          assert.deepEqual(selectToolRows(state.tools,f,"model:browser-managed").map(t=>t.id),["chrome-built-in-ai"]);
          assert.match(toolWorkflowNote(f),/not every browser or phone/i);
          assert.deepEqual(parseViewHash(makeSharedFragment("tools",{filter:f,access:"model:onnx"})).shared,{filter:f,access:"model:onnx"});
          assert.equal(matchesToolAccess({id:"other",name:"ONNX runtime",access:"Browser"},"model:onnx"),false);
        """)
    def test_related_onnx_runtime_is_not_a_required_service(self):
        self.check(r"""
          const frontend={id:"transformers-js",name:"Transformers.js"},runtime={id:"onnx-runtime-web",name:"ONNX Runtime Web"};
          state.tools=[frontend,runtime];state.sources=[];
          assert.match(toolImplementationMarkup(frontend),/data-tool-related="onnx-runtime-web"/);
          assert.match(toolImplementationMarkup(runtime),/data-tool-related="transformers-js"/);
          assert.match(toolCompareFields(frontend).find(x=>x[0]==="Related model runtime")[1],/ONNX Runtime/);
          assert.equal(toolConnectionRows(frontend).length,0);
          assert.equal(toolReleasePreview(runtime),null);
          assert.equal(toolNewsPreview(runtime).query,'"ONNX Runtime Web"');
          state.toolFilter="workflow:browser-ai";state.toolQuery="Transformers.js";
          assert.match(buildWorkflowChecklist().text,/Related model runtime: ONNX Runtime Web.*outside visible guides/);
          state.tools.push({...runtime});assert.equal(toolImplementationMarkup(frontend),"");
        """)

    def test_browser_local_news_evidence_is_narrow_and_reciprocal(self):
        self.check(r"""
          state.tools=[{id:"diffusers-js",name:"Diffusers.js"},{id:"webllm",name:"WebLLM"}];
          const item={id:"F-browser",headline:"Diffusion models locally, in your browser",summary:"Image generation",sourceName:"Publisher",sourceUrl:"https://example.test/browser"};
          const other={...item,headline:"WebGPU GPU benchmarks",summary:"A browser-based AI canvas"};
          assert.ok(taskEvidence(item).some(x=>x.id==="browser-local"&&x.field==="Headline"));
          assert.equal(taskEvidence(other).some(x=>x.id==="browser-local"),false);
          assert.equal(taskEvidence({...other,notes:"in-browser model inference"}).some(x=>x.id==="browser-local"),false);
          assert.ok(workflowReferences(item).some(x=>x.filter==="workflow:browser-ai"));
          assert.equal(workflowReferences({...item,notes:"Flags: availability_unverified."}).length,0);
          state.findings=[item,other];state.headlines=[{headline:"AI tools that run in browser via WebGPU"},{headline:"WebGPU"}];
          const row=workflowNewsRows("workflow:browser-ai")[0];
          assert.equal(row.task,"browser-local");assert.equal(row.radar,1);assert.equal(row.latest,1);
          assert.equal(workflowNewsRoute(row,"latest"),makeSharedFragment("timeline",{task:"browser-local"}));
          assert.deepEqual(parseViewHash(makeSharedFragment("radar",{task:"browser-local"})).shared,{task:"browser-local"});
        """)
