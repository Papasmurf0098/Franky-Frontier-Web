"""Local tool pairings are exact documented relationships, not keyword matches."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class DocumentedToolConnections(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_scoped_forward_reverse_connections_require_both_curated_tools(self):
        self.check("""
          const anything={id:"anythingllm",name:"AnythingLLM"},ollama={id:"ollama",name:"Ollama"},
            lm={id:"lm-studio",name:"LM Studio"},llm={id:"llm-cli",name:"LLM CLI"};
          state.tools=[anything,ollama,lm,llm,{id:"other",name:"Ollama"}];
          assert.deepEqual(toolConnectionRows(anything).map(x=>x.target.id),["ollama","lm-studio"]);
          assert.deepEqual(toolConnectionRows(llm).map(x=>x.target.id),["ollama","lm-studio"]);
          assert.deepEqual(toolConnectionRows(ollama).map(x=>x.target.id),["anythingllm","llm-cli"]);
          assert.equal(toolConnectionRows({id:"other",name:"Ollama"}).length,0);
          assert.equal(toolConnectionRows({id:"open-interpreter-rust"}).length,0);
          const html=toolConnectionMarkup(anything);
          assert.match(html,/data-tool-related="ollama"/);
          assert.match(html,/data-tool-connection-guide="anythingllm:ollama"/);
          assert.match(html,/https:\\/\\/docs.anythingllm.com\\/setup\\/llm-configuration\\/local\\/ollama/);
          assert.match(html,/separate|configured/i);
          assert.match(html,/setup required|not verified/i);
          state.tools=[anything,ollama];assert.deepEqual(toolConnectionRows(anything).map(x=>x.target.id),["ollama"]);
          assert.doesNotMatch(toolConnectionMarkup(anything),/data-tool-related="lm-studio"/);
          state.tools=[anything];assert.equal(toolConnectionMarkup(anything),"");
        """)

    def test_related_jump_clears_only_incompatible_current_filters(self):
        self.check("""
          const ollama={id:"ollama",category:"Local models",access:"Laptop | Low-code | Runs locally"};
          const lm={id:"lm-studio",category:"Local models",access:"Laptop | No-code | Runs locally"};
          assert.deepEqual(relatedToolFilters(ollama,"category:Document AI","effort:no-code"),{filter:"",access:"",query:""});
          assert.deepEqual(relatedToolFilters(ollama,"mode:local","effort:no-code"),{filter:"mode:local",access:"",query:""});
          assert.deepEqual(relatedToolFilters(lm,"mode:local","effort:no-code"),{filter:"mode:local",access:"effort:no-code",query:""});
          assert.deepEqual(relatedToolFilters(lm,"category:Document AI","device:laptop"),{filter:"",access:"device:laptop",query:""});
        """)

    def test_omlx_documented_provider_link_requires_both_tools(self):
        self.check("""
          const anything={id:"anythingllm",name:"AnythingLLM"},omlx={id:"omlx",name:"oMLX"};
          state.tools=[anything,omlx,{id:"other",name:"oMLX"}];
          assert.deepEqual(toolConnectionRows(anything).map(x=>x.target.id),["omlx"]);
          assert.deepEqual(toolConnectionRows(omlx).map(x=>x.target.id),["anythingllm"]);
          const html=toolConnectionMarkup(omlx);
          assert.match(html,/data-tool-related="anythingllm"/);
          assert.match(html,/https:\/\/docs.anythingllm.com\/setup\/llm-configuration\/local\/omlx/);
          assert.match(html,/MLX model/);
          assert.equal(toolConnectionRows({id:"other"}).length,0);
          state.tools=[omlx];assert.equal(toolConnectionMarkup(omlx),"");
        """)

    def test_llama_cpp_connection_scope_and_discovery(self):
        self.check(r"""
          const llama={id:"llama-cpp",name:"llama.cpp",category:"Local models",access:"Laptop | Code | Runs locally"},
            interpreter={id:"open-interpreter-rust",name:"Open Interpreter (Rust)",category:"Agent tools",access:"Laptop | Code | Runs locally"},
            other={id:"other",name:"Other",category:"Local models",access:"Laptop | Code | Runs locally"};
          state.tools=[llama,interpreter,other];
          assert.deepEqual(toolConnectionRows(llama).map(x=>x.target.id),["open-interpreter-rust"]);
          assert.deepEqual(toolConnectionRows(interpreter).map(x=>x.target.id),["llama-cpp"]);
          assert.match(toolConnectionMarkup(llama),/rust-v0\.0\.71/);
          assert.match(toolConnectionMarkup(llama),/GGUF/);
          assert.equal(TOOL_NEWS_TERMS.get("llama-cpp"),"llama.cpp");
          assert.equal(TOOL_RELEASE_SOURCES.has("llama-cpp"),false);
          assert.deepEqual(selectToolRows(state.tools,"mode:connections").map(x=>x.id),["llama-cpp","open-interpreter-rust"]);
          assert.deepEqual(toolFilterChoices(state.tools,"","device:laptop","llama.cpp").find(x=>x[1]==="mode:connections"),["Documented setup connections (1)","mode:connections"]);
          assert.deepEqual(relatedToolFilters(interpreter,"mode:connections","device:laptop","llama.cpp"),{filter:"mode:connections",access:"device:laptop",query:""});
          assert.match(toolCard(llama),/1 documented local connection/);
          assert.doesNotMatch(toolCard(other),/documented local connection/);
          state.tools=[llama,other];
          assert.equal(selectToolRows(state.tools,"mode:connections").length,0);
          assert.equal(toolConnectionMarkup(llama),"");
        """)

    def test_open_webui_exact_providers_and_existing_release_channels(self):
        self.check(r"""
          const webui={id:"open-webui",name:"Open WebUI"},comfy={id:"comfyui",name:"ComfyUI"};
          const ollama={id:"ollama",name:"Ollama"},llama={id:"llama-cpp",name:"llama.cpp"},lm={id:"lm-studio",name:"LM Studio"};
          state.tools=[webui,comfy,ollama,llama,lm,{id:"other",name:"Open WebUI"}];
          assert.deepEqual(toolConnectionRows(webui).map(x=>x.target.id),["ollama","llama-cpp","lm-studio"]);
          assert.deepEqual(toolConnectionRows(llama).map(x=>x.target.id),["open-webui"]);
          assert.equal(toolConnectionRows(comfy).length,0);
          assert.equal(toolConnectionRows({id:"other"}).length,0);
          assert.match(toolConnectionMarkup(webui),/starting-with-llama-cpp/);
          assert.equal(TOOL_NEWS_TERMS.get("open-webui"),"Open WebUI");
          assert.equal(TOOL_NEWS_TERMS.get("comfyui"),"ComfyUI");
          state.sources=[{name:"Open WebUI Releases"},{name:"ComfyUI Releases"},{name:"ComfyUI Preview"}];
          assert.equal(configuredToolReleaseSource(webui),"Open WebUI Releases");
          assert.equal(configuredToolReleaseSource(comfy),"ComfyUI Releases");
          assert.equal(releaseGuideForSource("Open WebUI Releases").id,"open-webui");
          assert.equal(releaseGuideForSource("ComfyUI Releases").id,"comfyui");
          assert.equal(releaseGuideForSource("ComfyUI Preview"),null);
          state.sources=[];assert.equal(configuredToolReleaseSource(comfy),"");
          state.tools=[webui,comfy];assert.equal(toolConnectionRows(webui).length,0);
        """)

    def test_mlx_lm_and_whisper_cpp_are_distinct_tools_not_release_or_provider_claims(self):
        self.check("""
          const lm={id:"mlx-lm",name:"MLX-LM",access:"Laptop | Code | Runs locally | Apple Silicon-focused"},
            whisper={id:"whisper",name:"Whisper",access:"Laptop | Code | Runs locally"},
            cpp={id:"whisper-cpp",name:"whisper.cpp",access:"Laptop | Code | Runs locally"};
          state.tools=[lm,whisper,cpp];
          assert.equal(TOOL_NEWS_TERMS.get(lm.id),"MLX-LM");
          assert.equal(TOOL_NEWS_TERMS.get(cpp.id),"whisper.cpp");
          assert.equal(TOOL_RELEASE_SOURCES.has(lm.id),false);
          assert.equal(TOOL_RELEASE_SOURCES.has(cpp.id),false);
          assert.equal(toolConnectionRows(lm).length,0);
          assert.equal(toolConnectionRows(cpp).length,0);
          assert.deepEqual(selectToolRows(state.tools,"","platform:apple-silicon").map(x=>x.id),["mlx-lm"]);
          assert.equal(selectToolRows(state.tools,"","","whisper.cpp")[0].id,"whisper-cpp");
        """)
