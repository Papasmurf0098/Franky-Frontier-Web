"""Documented Apple-local tools, explicit publisher scope and bounded feed."""
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard

BASE=Path(__file__).resolve().parents[1]

class AppleLocalTools(unittest.TestCase):
    def test_three_distinct_tools_with_specific_setup_and_privacy_caveats(self):
        tools={t["tool_id"]:t for t in load_tools(BASE/"config/foundational_tools.json")}
        jan=tools["jan-desktop"];draw=tools["draw-things"];code=tools["local-code"]
        self.assertEqual(jan["accessibility"],"Laptop | No-code | Runs locally | GGUF models | MLX models")
        self.assertIn("Apple Silicon",jan["why_foundational"])
        self.assertIn("GGUF",jan["why_foundational"]);self.assertIn("MLX",jan["why_foundational"])
        self.assertIn("https://docs.jan.ai/desktop",jan["why_foundational"])
        self.assertEqual(draw["category"],"Visual AI");self.assertIn("Both",draw["accessibility"])
        self.assertIn("cloud",draw["why_foundational"].lower());self.assertIn("https://drawthings.ai/",draw["why_foundational"])
        self.assertEqual(code["category"],"Agent tools");self.assertIn("Both",code["accessibility"])
        self.assertIn("macOS 26.0",code["why_foundational"]);self.assertIn("workspace",code["why_foundational"])
        self.assertIn("https://getlocalcode.app/about/",code["why_foundational"])
        self.assertNotEqual(draw["tool_id"],code["tool_id"])

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class AppleLocalToolsUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_local_connections_and_device_discovery(self):
        self.check(r"""
          const jan={id:"jan-desktop",name:"Jan Desktop",access:"Laptop | No-code | Runs locally"},
            draw={id:"draw-things",name:"Draw Things",access:"Both | No-code | Runs locally | Apple Silicon-focused"},
            code={id:"local-code",name:"Local Code by Draw Things",access:"Both | No-code | Runs locally | Apple Silicon-focused"},
            ollama={id:"ollama",name:"Ollama"},llama={id:"llama-cpp",name:"llama.cpp"},comfy={id:"comfyui",name:"ComfyUI"};
          state.tools=[jan,draw,code,ollama,llama,comfy];
          assert.deepEqual(selectToolRows(state.tools,"mode:local","device:phone").map(x=>x.id),["draw-things","local-code"]);
          assert.deepEqual(toolConnectionRows(jan).map(x=>x.target.id),["ollama","llama-cpp"]);
          assert.deepEqual(toolConnectionRows(draw).map(x=>x.target.id),["comfyui"]);
          assert.match(toolConnectionMarkup(draw),/gRPC/);
          assert.equal(toolConnectionRows(code).length,0);
          assert.equal(toolNewsPreview(jan).query,'"Jan Desktop"');
          state.tools.push({...draw});assert.equal(toolConnectionRows(draw).length,0);
        """)

    def test_shared_publisher_feed_has_explicit_separate_scope(self):
        self.check(r"""
          const draw={id:"draw-things",name:"Draw Things"},code={id:"local-code",name:"Local Code by Draw Things"},jan={id:"jan-desktop",name:"Jan Desktop"};
          state.tools=[draw,code,jan];
          state.sources=[{name:"Draw Things Announcements",retained_wire_count:3}];
          state.headlines=[{sourceName:"Draw Things Announcements",headline:"Local Code mobile"},{sourceName:"Other",headline:"Draw Things unofficial"}];
          assert.deepEqual(toolAnnouncementPreview(draw),{source:"Draw Things Announcements",wire:1,retained:3});
          assert.deepEqual(toolAnnouncementPreview(code),toolAnnouncementPreview(draw));
          assert.equal(toolAnnouncementPreview(jan),null);
          assert.equal(releaseGuideForSource("Draw Things Announcements"),null);
          assert.equal(toolReleasePreview(code),null);
          assert.equal(wireEventType({sourceName:"Draw Things Announcements"}),"other");
          assert.match(toolCard(draw),/shared publisher.*not product-specific/i);
          assert.match(toolCard(code),/data-tool-announcements="local-code"/);
          state.tools.push({...code});assert.equal(toolAnnouncementPreview(code),null);
          state.sources=[];assert.equal(toolAnnouncementPreview(draw),null);
        """)
