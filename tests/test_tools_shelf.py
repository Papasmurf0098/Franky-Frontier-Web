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
        self.assertTrue({"fish-speech","mlx-audio","transformers-js","n8n","mcp-inspector","piper","hermes-agent","pocketpal","anythingllm","llm-cli","open-interpreter-rust","omlx","mlx-vlm","docling","qwen-code","llama-cpp","open-webui","comfyui","mlx-lm","whisper-cpp"} <= ids)
        self.assertEqual(len(ids),len(tools))
        self.assertTrue(all("\nOfficial source: https://" in t["why_foundational"] for t in tools))
        store=temp_store(self)
        store.seed_tools(tools,"2026-12-30")
        first=store.dashboard_data()["foundationalTools"]
        store.seed_tools(tools,"2026-12-31")
        self.assertEqual(store.dashboard_data()["foundationalTools"],first)
        self.assertTrue({"jan-desktop","draw-things","local-code","jan-agent","aider"} <= ids)
        self.assertTrue({"claude-code","transformers-python","vllm","vllm-metal"} <= ids)
        self.assertEqual(len(first),49)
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
        self.assertEqual(pocketpal["accessibility"],"Phone | No-code | Runs locally | GGUF models")
        self.assertIn("https://github.com/a-ghorbani/pocketpal-ai",pocketpal["why_foundational"])
        self.assertIn("optional",pocketpal["why_foundational"].lower())
        anything=next(t for t in first if t["tool_id"]=="anythingllm")
        self.assertEqual(anything["category"],"Document AI")
        self.assertEqual(anything["accessibility"],"Laptop | No-code | Runs locally")
        self.assertIn("https://docs.anythingllm.com/installation-desktop/overview",anything["why_foundational"])
        self.assertIn("embedding",anything["why_foundational"].lower())
        self.assertIn("cloud",anything["why_foundational"].lower())
        self.assertIn("macOS 13.3",anything["why_foundational"])
        llm=next(t for t in first if t["tool_id"]=="llm-cli")
        self.assertEqual(llm["accessibility"],"Laptop | Code | Runs locally")
        self.assertIn("default",llm["why_foundational"].lower())
        self.assertIn("logs",llm["why_foundational"].lower())
        self.assertIn("https://llm.datasette.io/en/stable/",llm["why_foundational"])
        interpreter=next(t for t in first if t["tool_id"]=="open-interpreter-rust")
        self.assertEqual(interpreter["category"],"Agent tools")
        self.assertIn("0.0.71",interpreter["why_foundational"])
        self.assertIn("llama-server",interpreter["why_foundational"])
        self.assertIn("classic Python",interpreter["why_foundational"])
        self.assertIn("permissions",interpreter["why_foundational"].lower())
        omlx=next(t for t in first if t["tool_id"]=="omlx")
        mlx_audio=next(t for t in first if t["tool_id"]=="mlx-audio")
        self.assertEqual(omlx["category"],"Local models")
        self.assertEqual(omlx["accessibility"],"Laptop | Low-code | Runs locally | Apple Silicon-focused | MLX models")
        self.assertIn("Apple Silicon-focused",mlx_audio["accessibility"])
        self.assertIn("cache",omlx["why_foundational"].lower())
        self.assertIn("macOS",omlx["why_foundational"])
        self.assertIn("https://github.com/jundot/omlx",omlx["why_foundational"])
        llama=next(t for t in first if t["tool_id"]=="llama-cpp")
        self.assertEqual(llama["accessibility"],"Laptop | Code | Runs locally | GGUF models")
        self.assertIn("GGUF",llama["why_foundational"])
        self.assertIn("https://github.com/ggml-org/llama.cpp",llama["why_foundational"])
        webui=next(t for t in first if t["tool_id"]=="open-webui")
        comfy=next(t for t in first if t["tool_id"]=="comfyui")
        self.assertIn("https://docs.openwebui.com/",webui["why_foundational"])
        self.assertIn("stored",webui["why_foundational"])
        self.assertIn("hosted",webui["why_foundational"])
        self.assertEqual(comfy["category"],"Visual AI")
        self.assertIn("custom nodes",comfy["why_foundational"].lower())
        self.assertIn("https://docs.comfy.org/",comfy["why_foundational"])
        mlxlm=next(t for t in first if t["tool_id"]=="mlx-lm")
        wcpp=next(t for t in first if t["tool_id"]=="whisper-cpp")
        self.assertEqual(mlxlm["accessibility"],"Laptop | Code | Runs locally | Apple Silicon-focused | MLX models")
        self.assertIn("not recommended for production",mlxlm["why_foundational"])
        self.assertIn("https://github.com/ml-explore/mlx-lm",mlxlm["why_foundational"])
        self.assertEqual(wcpp["category"],"Speech")
        self.assertIn("C/C++",wcpp["why_foundational"])
        self.assertIn("https://github.com/ggml-org/whisper.cpp",wcpp["why_foundational"])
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
             ["All tools (4)",""],["Local-capable (2)","mode:local"],["Configured release channel (0)","mode:releases"],["Documented setup connections (0)","mode:connections"],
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

    def test_document_tool_release_scope_and_coverage(self):
        self.check("""
          const tool={id:"anythingllm",name:"AnythingLLM"};
          state.sources=[];assert.equal(toolReleasePreview(tool),null);
          state.sources=[{name:"AnythingLLM Releases",retained_wire_count:2}];
          state.headlines=[{sourceName:"AnythingLLM Releases",headline:"AnythingLLM v1.21.0"},
                           {sourceName:"Other",headline:"AnythingLLM reviewed"}];
          assert.deepEqual(toolReleasePreview(tool),{source:"AnythingLLM Releases",wire:1,retained:2});
          assert.equal(toolNewsPreview(tool).query,'"AnythingLLM"');
          assert.equal(wireEventType({sourceName:"AnythingLLM Releases"}),"release");
          assert.equal(wireEventType({sourceName:"Other",headline:"AnythingLLM release"}),"other");
          const html=toolCard(tool);
          assert.match(html,/1 latest official release headline/);
          assert.match(html,/2 retained/);
          assert.match(html,/data-tool-releases="anythingllm"/);
          assert.match(html,/data-source-health="AnythingLLM Releases"/);
          state.sources[0].retained_wire_count=0;
          assert.deepEqual(toolReleasePreview(tool),{source:"AnythingLLM Releases",wire:1});
          assert.match(toolCard(tool),/retained count unavailable/i);
          state.wireAll=[...state.headlines,{sourceName:"AnythingLLM Releases",headline:"AnythingLLM v1.20.0"}];
          assert.equal(toolReleasePreview(tool).retained,2);
        """)

    def test_tool_access_filters_combine_with_category_and_local_mode(self):
        self.check("""
          const tools=[{id:"a",category:"Assistant",access:"Both | No-code"},
             {id:"b",category:"Local models",access:"Phone | No-code | Runs locally"},
             {id:"c",category:"Document AI",access:"Laptop | No-code | Runs locally"},
             {id:"d",category:"Speech",access:"Laptop | Code | Runs locally"},
             {id:"e",category:"Models",access:"Browser | Code | Runs locally"},
             {id:"f",category:"Models",access:"Laptop | Low-code"},
             {id:"g",category:"Other",access:"Not Laptop | Not No-code"}];
          assert.deepEqual(selectToolRows(tools,"","device:phone").map(x=>x.id),["a","b"]);
          assert.deepEqual(selectToolRows(tools,"mode:local","device:phone").map(x=>x.id),["b"]);
          assert.deepEqual(selectToolRows(tools,"mode:local","effort:no-code").map(x=>x.id),["b","c"]);
          assert.deepEqual(selectToolRows(tools,"","device:laptop").map(x=>x.id),["a","c","d","f"]);
          assert.deepEqual(selectToolRows(tools,"","device:browser").map(x=>x.id),["e"]);
          assert.deepEqual(selectToolRows(tools,"","effort:code").map(x=>x.id),["d","e"]);
          assert.deepEqual(selectToolRows(tools,"","effort:low-code").map(x=>x.id),["f"]);
          assert.deepEqual(selectToolRows(tools,"category:Speech","effort:no-code"),[]);
          assert.deepEqual(toolAccessChoices(tools,"mode:local").find(x=>x[1]==="device:phone"),["Phone-labelled (1)","device:phone"]);
          assert.deepEqual(toolFilterChoices(tools,"","device:phone").find(x=>x[1]==="category:Speech"),["Speech (0)","category:Speech"]);
        """)

    def test_focus_recovery_uses_exact_tool_and_action(self):
        self.check("""
          const card=(id,controls=[])=>({dataset:{toolCard:id},querySelectorAll:()=>controls});
          const control=(owner,tag,attrs={})=>({tagName:tag,closest:()=>owner,getAttribute:key=>attrs[key]??null});
          const old=control(card("piper"),"BUTTON",{"data-tool-releases":"piper"});
          const key=toolFocusKey(old);
          const other=card("other"),current=card("piper");
          const wrong=control(other,"BUTTON",{"data-tool-releases":"piper"});
          const summary=control(current,"SUMMARY"),correct=control(current,"BUTTON",{"data-tool-releases":"piper"});
          other.querySelectorAll=()=>[wrong];current.querySelectorAll=()=>[summary,correct];
          const grid={querySelectorAll:()=>[other,current]};
          assert.equal(restoreToolFocusTarget(grid,key),correct);
          current.querySelectorAll=()=>[summary];
          assert.equal(restoreToolFocusTarget(grid,key),summary);
          assert.equal(restoreToolFocusTarget({querySelectorAll:()=>[other]},key),null);
          assert.equal(toolFocusKey(null),null);
        """)

    def test_core_cli_and_rust_agent_use_exact_official_channels_without_broad_search(self):
        self.check("""
          state.sources=[{name:"Ollama Releases",retained_wire_count:13},{name:"LLM CLI Releases",retained_wire_count:0},
                         {name:"Open Interpreter Rust Releases",retained_wire_count:6},
                         {name:"Open Interpreter Workstation Releases",retained_wire_count:9}];
          state.headlines=[{sourceName:"Ollama Releases",headline:"Ollama v1"},
                           {sourceName:"Open Interpreter Rust Releases",headline:"Open Interpreter Rust release"},
                           {sourceName:"Open Interpreter Workstation Releases",headline:"Workstation release"}];
          assert.deepEqual(toolReleasePreview({id:"ollama"}),{source:"Ollama Releases",wire:1,retained:13});
          assert.deepEqual(toolReleasePreview({id:"llm-cli"}),{source:"LLM CLI Releases",wire:0,retained:0});
          assert.deepEqual(toolReleasePreview({id:"open-interpreter-rust"}),{source:"Open Interpreter Rust Releases",wire:1,retained:6});
          assert.equal(toolNewsPreview({id:"llm-cli"}).query,'"LLM CLI"');
          assert.equal(toolNewsPreview({id:"open-interpreter-rust"}).query,'"Open Interpreter"');
          assert.equal(wireEventType({sourceName:"Open Interpreter Rust Releases"}),"release");
          assert.equal(wireEventType({sourceName:"Open Interpreter Workstation Releases"}),"other");
          assert.match(toolCard({id:"llm-cli",name:"LLM CLI"}),/0 retained/);
        """)

    def test_apple_silicon_focus_and_exact_omlx_release_channel(self):
        self.check("""
          const tools=[{id:"omlx",category:"Local models",access:"Laptop | Low-code | Runs locally | Apple Silicon-focused"},
            {id:"mlx-audio",category:"Speech",access:"Laptop | Code | Runs locally | Apple Silicon-focused"},
            {id:"ollama",category:"Local models",access:"Laptop | Low-code | Runs locally"},
            {id:"other",category:"Speech",access:"Not Apple Silicon-focused"}];
          assert.deepEqual(selectToolRows(tools,"mode:local","platform:apple-silicon").map(x=>x.id),["omlx","mlx-audio"]);
          assert.deepEqual(selectToolRows(tools,"category:Speech","platform:apple-silicon").map(x=>x.id),["mlx-audio"]);
          assert.deepEqual(toolAccessChoices(tools,"category:Local models").find(x=>x[1]==="platform:apple-silicon"),["Apple Silicon-focused (1)","platform:apple-silicon"]);
          state.sources=[{name:"oMLX Releases",retained_wire_count:5},{name:"Other oMLX Releases",retained_wire_count:10}];
          state.headlines=[{sourceName:"oMLX Releases",headline:"oMLX 0.8.9"},{sourceName:"Other oMLX Releases",headline:"Fork"}];
          assert.deepEqual(toolReleasePreview({id:"omlx"}),{source:"oMLX Releases",wire:1,retained:5});
          assert.equal(toolNewsPreview({id:"omlx"}).query,'"oMLX"');
          assert.equal(wireEventType({sourceName:"oMLX Releases"}),"release");
          assert.equal(wireEventType({sourceName:"Other oMLX Releases"}),"other");
        """)
