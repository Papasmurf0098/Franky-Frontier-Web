"""Docling curated local document conversion and exact source access."""
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard

class DoclingToolConfig(unittest.TestCase):
    def test_docling_scope_and_offline_setup_caveat(self):
        t=next(t for t in load_tools(Path(__file__).resolve().parents[1]/"config"/"foundational_tools.json") if t["tool_id"]=="docling")
        self.assertEqual(t["category"],"Document AI")
        self.assertEqual(t["accessibility"],"Laptop | Code | Runs locally")
        self.assertIn("EPUB",t["core_use_case"])
        self.assertIn("weights",t["why_foundational"])
        self.assertIn("https://github.com/docling-project/docling",t["why_foundational"])

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class DoclingToolUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_scope_release_and_no_implicit_integrations(self):
        self.check("""
          const tool={id:"docling",name:"Docling",category:"Document AI",access:"Laptop | Code | Runs locally",useCase:"Convert EPUB PDF documents to structured Markdown"};
          state.tools=[tool,{id:"anythingllm",name:"AnythingLLM"},{id:"docling-rs",name:"Docling Rust"}];
          state.sources=[{name:"Docling Releases",retained_wire_count:5},{name:"Docling Rust Releases",retained_wire_count:8}];
          state.headlines=[{sourceName:"Docling Releases"},{sourceName:"Docling Rust Releases"}];
          assert.deepEqual(selectToolRows(state.tools,"mode:releases","","epub").map(x=>x.id),["docling"]);
          assert.deepEqual(toolReleasePreview(tool),{source:"Docling Releases",wire:1,retained:5});
          assert.equal(releaseGuideForSource("Docling Releases").id,"docling");
          assert.equal(releaseGuideForSource("Docling Rust Releases"),null);
          assert.equal(wireEventType({sourceName:"Docling Releases"}),"release");
          assert.equal(wireEventType({sourceName:"Docling Rust Releases"}),"other");
          assert.equal(toolNewsPreview(tool).query,'"Docling"');
          assert.equal(toolConnectionRows(tool).length,0);
        """)
