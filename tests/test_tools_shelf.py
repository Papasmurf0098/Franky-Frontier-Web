"""Curated tool shelf remains schema-compatible and actionable without any network."""
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from .helpers import temp_store
from . import test_dashboard_logic as dashboard


class ToolsShelfConfig(unittest.TestCase):
    def test_existing_tools_preserved_and_expanded_with_official_references(self):
        tools=load_tools(Path(__file__).resolve().parents[1]/"config"/"foundational_tools.json")
        ids={t["tool_id"] for t in tools}
        old={"chatgpt","claude","gemini","zapier","hugging-face","ollama","lm-studio","whisper"}
        self.assertTrue(old <= ids)
        self.assertTrue({"fish-speech","mlx-audio","transformers-js","n8n","mcp-inspector","piper","hermes-agent","pocketpal"} <= ids)
        self.assertEqual(len(ids),len(tools))
        self.assertTrue(all("\nOfficial source: https://" in t["why_foundational"] for t in tools))
        store=temp_store(self)
        store.seed_tools(tools,"2026-12-30")
        first=store.dashboard_data()["foundationalTools"]
        store.seed_tools(tools,"2026-12-31")
        self.assertEqual(store.dashboard_data()["foundationalTools"],first)
        self.assertEqual(len(first),16)
        inspector=next(t for t in first if t["tool_id"]=="mcp-inspector")
        self.assertIn("https://github.com/modelcontextprotocol/inspector",inspector["why_foundational"])
        self.assertIn("Configured services",inspector["why_foundational"])
        piper=next(t for t in first if t["tool_id"]=="piper")
        self.assertEqual(piper["category"],"Speech")
        self.assertIn("https://github.com/OHF-Voice/piper1-gpl",piper["why_foundational"])
        self.assertIn("voice",piper["why_foundational"].lower())
        hermes=next(t for t in first if t["tool_id"]=="hermes-agent")
        self.assertEqual(hermes["category"],"Agent tools")
        self.assertIn("https://github.com/NousResearch/hermes-agent",hermes["why_foundational"])
        self.assertIn("permissions",hermes["why_foundational"].lower())
        pocketpal=next(t for t in first if t["tool_id"]=="pocketpal")
        self.assertEqual(pocketpal["accessibility"],"Phone | No-code | Runs locally")
        self.assertIn("https://github.com/a-ghorbani/pocketpal-ai",pocketpal["why_foundational"])
        self.assertIn("optional",pocketpal["why_foundational"].lower())
        self.assertTrue(all(t["date_added"]=="2026-12-30" for t in first))


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class ToolsShelfUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_tool_reference_is_safe_and_old_rows_remain_usable(self):
        self.check(r"""
            const [ok,old,bad,credential]=normalizeTools([
              {tool_id:"one",tool_name:"<tool>",category:"Speech",core_use_case:"Synthesis",accessibility:"Laptop | Code | Runs locally",why_foundational:"<details>\nOfficial source: https://github.com/example/tool"},
              {tool_id:"old",tool_name:"Old tool",category:"Assistant",why_foundational:"Still useful"},
              {tool_id:"bad",tool_name:"Bad",why_foundational:"Reason\nOfficial source: javascript:alert(1)"},
              {tool_id:"cred",tool_name:"Credentials",why_foundational:"Reason\nOfficial source: https://user:pass@example.test/path"}
            ]);
            assert.equal(ok.why,"<details>");assert.equal(ok.officialUrl,"https://github.com/example/tool");
            assert.equal(old.why,"Still useful");assert.equal(old.officialUrl,"");
            assert.equal(bad.officialUrl,"");assert.equal(credential.officialUrl,"");
            const html=toolCard(ok);
            assert.match(html,/href="https:\/\/github.com\/example\/tool"/);
            assert.match(html,/&lt;tool&gt;/);assert.match(html,/&lt;details&gt;/);
            assert.doesNotMatch(html,/Official source:|<tool>/);
            assert.doesNotMatch(toolCard(bad),/href=/);assert.doesNotMatch(toolCard(credential),/href=/);
        """)

    def test_category_and_local_mode_match_exact_access_tokens(self):
        self.check("""
            const tools=[
              {id:"a",category:"Speech",access:"Laptop | Code | Runs locally"},
              {id:"b",category:"Speech",access:"Laptop | Code | Does not run locally"},
              {id:"c",category:"Automation",access:"Laptop | Self-host option"},
              {id:"d",category:"Local models",access:"Laptop | Runs locally"}
            ];
            assert.deepEqual(selectToolRows(tools,"").map(x=>x.id),["a","b","c","d"]);
            assert.deepEqual(selectToolRows(tools,"mode:local").map(x=>x.id),["a","d"]);
            assert.deepEqual(selectToolRows(tools,"category:Speech").map(x=>x.id),["a","b"]);
            assert.equal(selectToolRows(tools,"category:Missing").length,0);
            assert.deepEqual(toolFilterChoices(tools,"category:Missing"),[
             ["All tools (4)",""],["Local-capable (2)","mode:local"],
             ["Automation (1)","category:Automation"],["Local models (1)","category:Local models"],
             ["Speech (2)","category:Speech"],["Missing (not on this edition’s shelf)","category:Missing"]
            ]);
        """)

    def test_tool_news_preview_uses_same_explicit_search_without_changing_filters(self):
        self.check("""
            state.filters.search="unrelated private query";
            state.findings=[{headline:"Ollama release"},{headline:"Other",summary:"Install Ollama"}];
            state.headlines=[{headline:"Ollama guide"},{headline:"Other"}];
            const before=JSON.stringify(state.filters);
            const result=toolNewsPreview({id:"ollama"});
            assert.deepEqual(result,{query:'"Ollama"',wire:1,radar:2});
            assert.equal(JSON.stringify(state.filters),before);
            assert.equal(toolNewsPreview({id:"unknown",name:"Ollama"}),null);
            assert.equal(toolNewsPreview({id:"fish-speech"}).query,'"Fish Audio"');
            assert.equal(toolNewsPreview({id:"mcp-inspector"}).query,'"MCP Inspector"');
            const markup=toolCard({id:"ollama",name:"Ollama",why:"Use it locally"});
            assert.match(markup,/data-tool-news="ollama"/);
            assert.match(markup,/1 latest Wire · 2 Radar/);
            assert.match(markup,/Search retained Wire/);
        """)

    def test_exact_release_source_actions_only_when_configured(self):
        self.check("""
            const tool={id:"piper",name:"Piper"};state.sources=[];
            assert.equal(toolReleasePreview(tool),null);
            state.sources=[{name:"Piper Releases"},{name:"MCP Inspector Releases"},{name:"MLX Audio Releases"},{name:"Hermes Agent Stable Releases"},{name:"PocketPal AI Releases"}];
            state.headlines=[{sourceName:"Piper Releases",headline:"Piper v1.9.3"},{sourceName:"Other",headline:"Piper release"}];
            assert.deepEqual(toolReleasePreview(tool),{source:"Piper Releases",wire:1});
            assert.deepEqual(toolReleasePreview({id:"mcp-inspector"}),{source:"MCP Inspector Releases",wire:0});
            assert.equal(toolReleasePreview({id:"unknown",name:"Piper"}),null);
            assert.match(toolCard(tool),/data-tool-releases="piper"/);
            assert.match(toolCard(tool),/1 latest official release headline/);
            assert.equal(toolNewsPreview(tool).query,'"Piper"');
            assert.deepEqual(toolReleasePreview({id:"hermes-agent"}),{source:"Hermes Agent Stable Releases",wire:0});
            assert.equal(toolNewsPreview({id:"hermes-agent"}).query,'"Hermes Agent"');
            assert.deepEqual(toolReleasePreview({id:"pocketpal"}),{source:"PocketPal AI Releases",wire:0});
            assert.equal(toolNewsPreview({id:"pocketpal"}).query,'"PocketPal AI"');
        """)
