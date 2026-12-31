"""Tools shelf links are explicit; exact IDs remain independent of search text."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class ToolSharedView(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_tools_routes_strict_and_independent(self):
        self.check("""
          const values={query:"OCR + MLX",filter:"mode:connections",access:"device:laptop"};
          const place=parseViewHash(makeSharedFragment("tools",values));
          assert.equal(place.page,"radar");assert.equal(place.anchor,"tools");assert.equal(place.sharePage,"tools");
          assert.deepEqual(place.shared,values);
          assert.deepEqual(parseViewHash(makeSharedFragment("tools",{filter:"id:llama-cpp"})).shared,{filter:"id:llama-cpp"});
          assert.equal(parseViewHash("#tools").anchor,"tools");
          for(const fragment of [
             "#tools?v=2","#tools?v=1&query=x&query=y","#tools?v=1&access=bad",
             "#tools?v=1&filter=mode:bad","#tools?v=1&filter=id:bad%2Fid",
             "#tools?v=1&priority=High","#tools?v=1&query="+ "x".repeat(121)
          ]) {
            assert.equal(parseViewHash(fragment).invalidView,true,fragment);
            assert.equal(parseViewHash(fragment).sharePage,"tools");
          }
          state.toolFilter="mode:connections";state.toolAccessFilter="device:laptop";state.toolQuery="OCR + MLX";
          assert.deepEqual(currentSharedValues("tools"),values);
        """)

    def test_exact_tool_selection_does_not_broaden_on_missing_tool(self):
        self.check("""
          const real={id:"llama-cpp",name:"llama.cpp",category:"Local models"},fake={id:"other",name:"llama.cpp",category:"Local models"};
          state.tools=[real,fake];
          assert.deepEqual(selectToolRows(state.tools,"id:llama-cpp").map(x=>x.id),["llama-cpp"]);
          assert.deepEqual(selectToolRows(state.tools,"id:missing"),[]);
          assert.match(toolFilterChoices(state.tools,"id:llama-cpp").find(x=>x[1]==="id:llama-cpp")[0],/llama.cpp.*1/);
          assert.match(toolFilterChoices(state.tools,"id:missing").find(x=>x[1]==="id:missing")[0],/not on this edition/);
          assert.equal(relatedToolFilters(fake,"id:llama-cpp","","").filter,"");
          assert.match(toolCard(real),/data-tool-share="llama-cpp"/);
          assert.doesNotMatch(toolCard({id:"invalid/url",name:"Bad"}),/data-tool-share=/);
        """)

    def test_copy_exact_tool_omits_current_shelf_query_and_filters(self):
        self.check("""
          const status={hidden:true,textContent:""};
          const input={hidden:true,value:"",focus(){this.focused=true},select(){this.selected=true}};
          document.getElementById=id=>id==="toolsShareStatus"?status:input;
          global.window={location:{href:"https://example.test/repo/?remove=1#tools"}};
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{}}});
          state.toolQuery="private search";state.toolFilter="mode:connections";state.toolAccessFilter="effort:code";
          state.tools=[{id:"llama-cpp",name:"llama.cpp"}];
          (async()=>{
            await copySharedView("tools",{filter:"id:llama-cpp"});
            assert.match(status.textContent,/manually/);
            assert(input.selected);
            const hash=new URL(input.value).hash;
            assert.deepEqual(parseViewHash(hash).shared,{filter:"id:llama-cpp"});
            assert.equal(input.value.includes("private"),false);
            assert.equal(state.toolQuery,"private search");
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_source_health_links_only_exact_configured_curated_release_guides(self):
        self.check(r"""
          const source={name:"Ollama Releases",status:"ok"};
          const sameName={name:"Ollama Blog",status:"ok"};
          state.sources=[source,sameName];
          state.tools=[{id:"ollama",name:"Ollama"}];
          const html=sourceCard(source,0);
          assert.match(html,/data-source-tool-guide="ollama"/);
          assert.match(html,/#tools\?v=1&amp;filter=id%3Aollama/);
          assert.doesNotMatch(sourceCard(sameName,0),/data-source-tool-guide/);
          state.tools=[];assert.doesNotMatch(sourceCard(source,0),/data-source-tool-guide/);
        """)
