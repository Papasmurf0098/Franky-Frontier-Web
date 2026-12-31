"""Workflow news links count explicit task evidence and keep tool state intact."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class WorkflowNews(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_counts_are_exact_by_task_not_tool_or_current_filters(self):
        self.check("""
          state.tools=[{id:"docling",name:"Docling"},{id:"anythingllm",name:"AnythingLLM"}];
          state.toolFilter="workflow:documents";state.toolQuery="Docling";state.toolAccessFilter="Laptop";
          state.filters.search="no matches";state.filters.priority="High";
          state.findings=[{headline:"Text embeddings and document retrieval"},{headline:"No text embeddings yet"},{headline:"Docling update"}];
          state.headlines=[{headline:"Text embeddings"},{headline:"Reranking"}];
          state.wireAll=null;
          const rows=workflowNewsRows(state.toolFilter);
          assert.deepEqual(rows.map(x=>[x.task,x.radar,x.latest,x.retained]),[["rag",1,0,null],["document",0,0,null],["embedding",2,1,null],["ranking",0,1,null]]);
          state.wireAll=[...state.headlines,{headline:"Document retrieval"},{headline:"Text embeddings"}];
          assert.equal(workflowNewsRows(state.toolFilter).find(x=>x.task==="embedding").retained,2);
          assert.deepEqual(workflowNewsRows("id:docling"),[]);
          state.tools=[];assert.deepEqual(workflowNewsRows("workflow:documents"),[]);
        """)

    def test_links_are_exact_task_views_and_explicit_archive_choice(self):
        self.check("""
          state.tools=[{id:"ollama",name:"Ollama"}];state.toolFilter="workflow:model-serving";
          state.findings=[{headline:"Text generation"}];state.headlines=[{headline:"Inference server"}];
          state.wireAll=null;
          const rows=workflowNewsRows(state.toolFilter);
          const generation=rows.find(x=>x.task==="text-generation");
          assert.equal(workflowNewsRoute(generation,"radar"),makeSharedFragment("radar",{task:"text-generation"}));
          assert.equal(workflowNewsRoute(generation,"latest"),"");
          assert.equal(workflowNewsRoute(generation,"retained"),makeSharedFragment("timeline",{task:"text-generation",scope:"all"}));
          const serving=rows.find(x=>x.task==="serving");
          assert.equal(workflowNewsRoute(serving,"latest"),makeSharedFragment("timeline",{task:"serving"}));
          assert.equal(workflowNewsRoute(serving,"radar"),"");
          assert.equal(workflowNewsRoute(serving,"unknown"),"");
          const html=workflowNewsMarkup(rows);
          assert.match(html,/Load retained Wire/);assert.match(html,/count unknown/);
          assert.match(html,/not verified compatibility/);
          state.wireAll=[...state.headlines];assert.equal(workflowNewsRoute(workflowNewsRows(state.toolFilter)[0],"retained"),"");
        """)

    def test_navigation_revalidates_current_workflow_and_counts(self):
        self.check("""
          state.tools=[{id:"ollama",name:"Ollama"}];state.toolFilter="workflow:model-serving";
          state.toolQuery="ollama";state.toolAccessFilter="Laptop";
          state.toolCompareMode=true;state.toolCompareIds=["ollama"];
          state.findings=[{headline:"Text generation"}];state.headlines=[];state.wireAll=null;
          state.page="radar";activePageAnchor="tools";
          const before=JSON.stringify([state.toolQuery,state.toolFilter,state.toolAccessFilter,state.toolCompareIds,state.toolCompareMode]);
          let targetRoute="";go=hash=>{targetRoute=hash};
          assert.equal(startWorkflowNews("workflow:documents","text-generation","radar"),false);
          assert.equal(startWorkflowNews(state.toolFilter,"embedding","radar"),false);
          assert.equal(startWorkflowNews(state.toolFilter,"text-generation","latest"),false);
          assert.equal(startWorkflowNews(state.toolFilter,"text-generation","radar"),true);
          assert.equal(targetRoute,"radar?v=1&task=text-generation");
          assert.equal(JSON.stringify([state.toolQuery,state.toolFilter,state.toolAccessFilter,state.toolCompareIds,state.toolCompareMode]),before);
          state.page="radar";activePageAnchor="findings";
          assert.equal(returnFromWorkflowNews(),true);assert.equal(targetRoute,"tools");
          assert.equal(returnFromWorkflowNews(),false);
          assert.equal(JSON.stringify([state.toolQuery,state.toolFilter,state.toolAccessFilter,state.toolCompareIds,state.toolCompareMode]),before);
        """)

    def test_route_departure_drops_transient_return_and_nested_origin_is_preserved(self):
        self.check("""
          state.tools=[{id:"ollama",name:"Ollama"}];state.toolFilter="workflow:model-serving";
          state.findings=[{headline:"Text generation"}];state.page="radar";activePageAnchor="tools";
          const origin={key:"old",filter:state.toolFilter,from:"detail"};
          workflowVisit=origin;go=()=>{};
          assert.ok(startWorkflowNews(state.toolFilter,"text-generation","radar"));
          assert.equal(workflowNewsVisit.origin,origin);
          const queue=[];global.requestAnimationFrame=fn=>queue.push(fn);
          state.page="radar";activePageAnchor="findings";updateWorkflowNewsRoute("radar","findings");
          assert.ok(workflowNewsVisit);
          workflowVisit=null;
          assert.ok(returnFromWorkflowNews());assert.equal(workflowVisit,origin);
          state.page="radar";activePageAnchor="tools";updateWorkflowNewsRoute("radar","tools");
          assert.equal(workflowNewsVisit,null);
          assert.ok(startWorkflowNews(state.toolFilter,"text-generation","radar"));
          updateWorkflowNewsRoute("home","");
          assert.equal(workflowNewsVisit,null);
          assert.equal(returnFromWorkflowNews(),false);
        """)
