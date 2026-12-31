"""Guide discovery uses exactly the same bounded evidence as visible guide links."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class GuideDiscovery(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_radar_counts_and_recovery_respect_other_facets(self):
        self.check(r"""
          state.tools=[{id:"ollama",name:"Ollama"},{id:"docling",name:"Docling"}];
          const rows=[
            {sourceUrl:"https://example.test/a",sourceName:"A",headline:"Ollama release",priority:"High"},
            {sourceUrl:"https://example.test/b",sourceName:"A",headline:"Docling report",priority:"High"},
            {sourceUrl:"https://example.test/c",sourceName:"B",headline:"Ollama update",priority:"High"},
            {sourceUrl:"https://example.test/d",sourceName:"A",headline:"Other",notes:"Ollama",priority:"High"}
          ];
          state.filters.guide="id:ollama";state.filters.source="A";
          let result=selectRadarRows(rows,"");
          assert.deepEqual(result.matches,[rows[0]]);
          assert.equal(result.guideTotal,3);
          assert.equal(result.guideAny,2);
          assert.equal(result.guideCounts.get("docling"),1);
          assert.equal(result.sourceCounts.get("A"),1);
          assert.equal(result.sourceCounts.get("B"),1);
          assert.deepEqual(rows.filter(x=>matchesFilters(x,"")),result.matches);
          state.filters.guide="id:removed";
          result=selectRadarRows(rows,"");
          assert.equal(result.matches.length,0);
          assert.match(radarRecoveryActions(result,rows,""),/Clear related tool guide \(3\)/);
          assert.match(JSON.stringify(guideFilterChoices(result,"id:removed","findings")),/not on this edition/);
          assert.ok(activeRadarFacets().some(x=>x.key==="guide"));
        """)

    def test_wire_counts_exact_references_and_shared_routes(self):
        self.check(r"""
          state.tools=[{id:"ollama",name:"Ollama"},{id:"docling",name:"Docling"}];
          const rows=[
            {url:"https://example.test/a",sourceName:"A",headline:"Ollama"},
            {url:"https://example.test/b",sourceName:"A",headline:"Docling"},
            {url:"https://example.test/c",sourceName:"B",headline:"Ollama"},
            {url:"https://example.test/d",sourceName:"A",headline:"OllamaX",notes:"Ollama"}
          ];
          const select=guide=>selectWireRows(rows,{source:"A",guide});
          let result=select("any");
          assert.deepEqual(result.pool,rows.slice(0,2));
          assert.equal(result.guideTotal,3);
          assert.equal(result.guideAny,2);
          result=select("id:ollama");
          assert.deepEqual(result.pool,[rows[0]]);
          assert.equal(result.sourceCounts.get("B"),1);
          assert.equal(result.guideCounts.get("docling"),1);
          assert.equal(select("id:missing").pool.length,0);
          assert.equal(parseViewHash(makeSharedFragment("timeline",{guide:"id:ollama",source:"A",scope:"all"})).shared.guide,"id:ollama");
          assert.equal(parseViewHash("#radar?v=1&guide=bad").invalidView,true);
          assert.equal(parseViewHash("#radar?v=1&guide=any").shared.guide,"any");
          assert.equal(wireRefinementFacets({guide:"id:ollama"})[0].key,"guide");
        """)

    def test_reciprocal_guide_counts_are_bounded_and_do_not_load_archive(self):
        self.check(r"""
          const tool={id:"ollama",name:"Ollama"};
          state.tools=[tool,{id:"docling",name:"Docling"}];
          state.headlines=[{url:"https://example.test/a",headline:"Ollama"}, {url:"https://example.test/b",headline:"OllamaX"}];
          state.findings=[{sourceUrl:"https://example.test/c",headline:"Docling",summary:"Ollama"}];
          let counts=guideNewsCounts(),row=counts.get(tool.id);
          assert.deepEqual(row,{radar:1,wire:1,retained:null});
          assert.match(toolCard(tool,"",counts),/Related guide evidence/);
          assert.match(guideNewsMarkup(tool,row),/Retained Wire \(load to count\)/);
          assert.equal(parseViewHash(guideNewsRoute(tool,"retained")).shared.scope,"all");
          state.wireAll=[...state.headlines,{url:"https://example.test/d",headline:"Ollama"}];
          assert.equal(guideNewsCounts().get(tool.id).retained,2);
          state.tools.push({...tool});
          assert.equal(guideNewsCounts().has(tool.id),false);
          assert.equal(guideNewsRoute(tool,"radar"),"");
        """)

    def test_guide_navigation_rejects_stale_guide_and_preserves_tool_context(self):
        self.check(r"""
          const tool={id:"ollama",name:"Ollama"};
          state.tools=[tool];state.page="radar";activePageAnchor="tools";
          state.toolFilter="id:ollama";state.toolQuery="local";state.toolCompareIds=["ollama"];
          const routes=[];go=hash=>routes.push(hash);
          assert.equal(startGuideNews("ollama","retained"),true);
          assert.match(routes[0],/timeline\?v=1&guide=id%3Aollama&scope=all/);
          assert.equal(workflowNewsVisit.guideId,"ollama");
          assert.equal(state.toolQuery,"local");
          state.page="wire";activePageAnchor="";
          assert.equal(returnFromWorkflowNews(),true);
          assert.equal(routes[1],"tools");
          assert.deepEqual(state.toolCompareIds,["ollama"]);
          state.page="radar";activePageAnchor="tools";state.tools.push({...tool});
          assert.equal(startGuideNews("ollama","radar"),false);
        """)

    def test_guide_cache_invalidates_on_record_and_shelf_evidence_changes(self):
        self.check(r"""
          const tool={id:"ollama",name:"Ollama",officialUrl:"https://example.test/ollama"};
          const item={url:"https://example.test/news",headline:"Ollama",summary:""};
          state.tools=[tool];
          const refs=directGuideReferences(item);
          assert.equal(refs.length,1);
          assert.equal(directGuideReferences(item),refs,"unchanged evidence reuses results");
          item.headline="Different product";
          assert.equal(directGuideReferences(item).length,0);
          item.url=tool.officialUrl;
          assert.equal(directGuideReferences(item)[0].evidence,"Exact guide reference URL");
          tool.officialUrl="https://example.test/replacement";
          assert.equal(directGuideReferences(item).length,0);
          item.summary="Ollama";
          assert.equal(directGuideReferences(item)[0].evidence,"Summary mention");
          state.tools.push({...tool});
          assert.equal(directGuideReferences(item).length,0);
        """)
