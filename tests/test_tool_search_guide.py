"""Curated shelf search and exact release-source return paths."""
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard

class MLXVLMToolConfig(unittest.TestCase):
    def test_scoped_local_multimodal_tool(self):
        tools=load_tools(Path(__file__).resolve().parents[1]/"config"/"foundational_tools.json")
        t=next(x for x in tools if x["tool_id"]=="mlx-vlm")
        self.assertEqual(t["category"],"Local models")
        self.assertEqual(t["accessibility"],"Laptop | Code | Runs locally | Apple Silicon-focused | MLX models")
        self.assertIn("https://github.com/Neywa-Labs/mlx-vlm",t["why_foundational"])
        self.assertIn("model",t["why_foundational"].lower())
        self.assertIn("OCR",t["core_use_case"])

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class ToolSearchGuide(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_tool_search_matches_curated_word_starts_only_with_counts(self):
        self.check("""
          const rows=[
            {id:"vlm",name:"MLX-VLM",category:"Local models",access:"Laptop | Code | Runs locally | Apple Silicon-focused",useCase:"Vision and OCR",why:"Model-dependent"},
            {id:"audio",name:"MLX Audio",category:"Speech",access:"Laptop | Code | Runs locally | Apple Silicon-focused",useCase:"Speech synthesis"},
            {id:"other",name:"Micro model",category:"Document AI",access:"Laptop | Low-code",useCase:"Not a vision model"},
            {id:"accent",name:"Café",category:"Assistant",access:"Both | No-code",useCase:"Draft"}
          ];
          const ids=(query,filter="",access="")=>selectToolRows(rows,filter,access,query).map(x=>x.id);
          assert.deepEqual(ids("mlx vlm"),["vlm"]);
          assert.deepEqual(ids("OCR"),["vlm"]);
          assert.deepEqual(ids("cafe"),["accent"]);
          assert.deepEqual(ids("mlx","mode:local","platform:apple-silicon"),["vlm","audio"]);
          assert.deepEqual(ids("mlx","category:Speech"),["audio"]);
          assert.deepEqual(ids("ocr","category:Speech"),[]);
          assert.deepEqual(ids("!!!"),[]);
          assert.deepEqual(ids("not vision"),["other"]);
          assert.deepEqual(toolFilterChoices(rows,"","platform:apple-silicon","mlx").find(x=>x[1]==="category:Speech"),["Speech (1)","category:Speech"]);
          assert.deepEqual(toolAccessChoices(rows,"mode:local","ocr").find(x=>x[1]==="platform:apple-silicon"),["Apple Silicon-focused (1)","platform:apple-silicon"]);
          assert.equal(relatedToolFilters(rows[0],"mode:local","platform:apple-silicon","ocr").query,"ocr");
          assert.deepEqual(relatedToolFilters(rows[1],"mode:local","platform:apple-silicon","ocr"),{filter:"mode:local",access:"platform:apple-silicon",query:""});
        """)

    def test_exact_release_reverse_guide_requires_configured_source_and_curated_tool(self):
        self.check("""
          const vlm={id:"mlx-vlm",name:"MLX-VLM"},other={id:"fake",name:"MLX-VLM"};
          state.tools=[vlm,other];state.sources=[{name:"MLX-VLM Releases",retained_wire_count:5},{name:"Other MLX-VLM Releases",retained_wire_count:9}];
          state.headlines=[{sourceName:"MLX-VLM Releases"},{sourceName:"Other MLX-VLM Releases"}];
          assert.equal(releaseGuideForSource("MLX-VLM Releases")?.id,"mlx-vlm");
          assert.equal(releaseGuideForSource("Other MLX-VLM Releases"),null);
          assert.equal(releaseGuideForSource(""),null);
          assert.deepEqual(toolReleasePreview(vlm),{source:"MLX-VLM Releases",wire:1,retained:5});
          assert.equal(toolNewsPreview(vlm).query,'"MLX-VLM"');
          assert.equal(wireEventType({sourceName:"MLX-VLM Releases"}),"release");
          assert.equal(wireEventType({sourceName:"Other MLX-VLM Releases"}),"other");
          state.tools=[other];assert.equal(releaseGuideForSource("MLX-VLM Releases"),null);
          state.tools=[vlm];state.sources=[];assert.equal(releaseGuideForSource("MLX-VLM Releases"),null);
        """)

    def test_search_ranks_exact_name_first_and_release_facet_is_exact(self):
        self.check("""
          const rows=[
            {id:"mlx-vlm",name:"MLX-VLM",category:"Local models",access:"Laptop | Code | Runs locally | Apple Silicon-focused",useCase:"Visual tools",why:"MLX audio models"},
            {id:"fake",name:"MLX Audio notes",category:"Speech",access:"Laptop | Code",why:"Third-party"},
            {id:"mlx-audio",name:"MLX Audio",category:"Speech",access:"Laptop | Code | Runs locally | Apple Silicon-focused",useCase:"Speech"}
          ];
          state.sources=[{name:"MLX-VLM Releases",status:"circuit_open"},{name:"MLX Audio Releases",status:"ok"},{name:"Fake releases"}];
          assert.deepEqual(selectToolRows(rows,"","","mlx audio").map(x=>x.id),["mlx-audio","fake","mlx-vlm"]);
          assert.deepEqual(selectToolRows(rows,"").map(x=>x.id),["mlx-vlm","fake","mlx-audio"]);
          assert.deepEqual(selectToolRows(rows,"mode:releases").map(x=>x.id),["mlx-vlm","mlx-audio"]);
          assert.deepEqual(selectToolRows(rows,"mode:releases","platform:apple-silicon","mlx audio").map(x=>x.id),["mlx-audio","mlx-vlm"]);
          assert.deepEqual(toolFilterChoices(rows,"","","mlx audio").find(x=>x[1]==="mode:releases"),["Configured release channel (2)","mode:releases"]);
          assert.equal(relatedToolFilters(rows[0],"mode:releases","","mlx").filter,"mode:releases");
          assert.equal(relatedToolFilters(rows[1],"mode:releases","","mlx").filter,"");
          state.sources=[{name:"Other MLX-VLM Releases"},{name:"MLX Audio Releases"}];
          assert.deepEqual(selectToolRows(rows,"mode:releases").map(x=>x.id),["mlx-audio"]);
        """)
