"""Recorded task evidence links to existing guides, never an inferred integration."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class WorkflowReferences(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_exact_task_to_workflow_mapping_is_bounded_and_deduplicated(self):
        self.check("""
          state.tools=[{id:"piper",name:"Piper"},{id:"mlx-audio",name:"MLX Audio"},
            {id:"whisper",name:"Whisper"},{id:"docling",name:"Docling"},
            {id:"anythingllm",name:"AnythingLLM"},{id:"qwen-code",name:"Qwen Code"},
            {id:"draw-things",name:"Draw Things"}];
          const base={id:"F-1",sourceName:"Publisher",sourceUrl:"https://example.test/a",headline:"Speech synthesis and transcription"};
          assert.deepEqual(workflowReferences(base).map(r=>r.filter),["workflow:narration","workflow:transcription"]);
          assert.equal(workflowReferences(base)[0].count,3);
          assert.deepEqual(workflowReferences({...base,headline:"Document retrieval and PDF conversion"}).map(r=>r.filter),["workflow:documents"]);
          assert.deepEqual(workflowReferences({...base,headline:"Image generation and video generation"}).map(r=>r.filter),["workflow:visual"]);
          assert.deepEqual(workflowReferences({...base,headline:"Image understanding"}),[]);
          assert.deepEqual(workflowReferences({...base,headline:"News about audio and AI"}),[]);
          assert.deepEqual(workflowReferences({...base,headline:"Speech synthesis, transcription and coding agent"}).map(r=>r.filter),["workflow:narration","workflow:transcription"]);
          state.tools=[{id:"piper",name:"Piper"},{id:"piper",name:"Duplicate"}];
          assert.deepEqual(workflowReferences(base),[]);
        """)

    def test_known_context_and_uncertain_availability_do_not_create_links(self):
        self.check("""
          state.tools=[{id:"piper",name:"Piper"}];
          const item={id:"F-1",sourceName:"Publisher",sourceUrl:"https://example.test/a",headline:"Speech synthesis"};
          for(const row of [{...item,headline:"Ask HN: Speech synthesis?",sourceName:"Hacker News: AI"},
            {...item,notes:"Flags: availability_unverified."},{...item,notes:"Flags: corporate_news."},
            {...item,sourceName:"OpenAI News",sourceUrl:"https://openai.com/business/customer-stories/example"}])
            assert.deepEqual(workflowReferences(row),[]);
          assert.deepEqual(workflowReferences({...item,id:""}),[]);
          const html=workflowReferenceMarkup(item,"detail");
          assert.match(html,/separate reference/i);
          assert.match(html,/#tools\\?v=1&amp;filter=workflow%3Anarration/);
          assert.match(html,/not verified compatibility/i);
        """)

    def test_navigation_revalidates_live_exact_identity_and_current_tool_rows(self):
        self.check("""
          const item={id:"F-1",sourceName:"Publisher",sourceUrl:"https://example.test/a",headline:"Speech synthesis"};
          const key=compareKey(item);
          state.tools=[{id:"piper",name:"Piper"}];
          state.findings=[item];
          state.meta.generatedAt="edition-1";
          activeDetail={kind:"radar",id:item.id,sourceName:item.sourceName,sourceUrl:item.sourceUrl,edition:"edition-1"};
          assert.equal(workflowReferenceTarget(key,"workflow:narration","detail"),item);
          assert.equal(workflowReferenceTarget(key,"workflow:transcription","detail"),null);
          assert.equal(workflowReferenceTarget(key,"workflow:narration","comparison"),null);
          state.compareMode=true;state.compareKeys=[key];
          assert.equal(workflowReferenceTarget(key,"workflow:narration","comparison"),item);
          activeDetail.edition="older";
          assert.equal(workflowReferenceTarget(key,"workflow:narration","detail"),null);
          state.findings=[item,{...item}];
          assert.equal(workflowReferenceTarget(key,"workflow:narration","comparison"),null);
          state.findings=[item];state.tools=[];
          assert.equal(workflowReferenceTarget(key,"workflow:narration","comparison"),null);
        """)

    def test_return_uses_bare_route_to_preserve_current_filters_not_old_shared_hash(self):
        self.check("""
          assert.equal(workflowOriginRoute("radar","tools",false,"comparison"),"findings");
          assert.equal(workflowOriginRoute("radar","watchlist",false,"detail"),"watchlist");
          assert.equal(workflowOriginRoute("wire","desk-Labs",false,"detail"),"desk-Labs");
          assert.equal(workflowOriginRoute("wire","",true,"detail"),"timeline");
          assert.equal(workflowOriginRoute("home","",false,"detail"),"home");
          assert.equal(workflowOriginRoute("sources","scanHistory",false,"detail"),"findings");
        """)

    def test_comparison_and_copied_selection_have_same_reference_links(self):
        self.check("""
          state.tools=[{id:"piper",name:"Piper"}];
          const [item]=normalizeFindings([{finding_id:"F-1",headline:"Speech synthesis",
            source_name:"Publisher",source_url:"https://example.test/a",score:4.5,date:"2026-12-30"}]);
          const original=JSON.stringify(item);
          assert.match(compareCard(item),/data-workflow-reference/);
          assert.match(compareCard(item),/data-workflow-from="comparison"/);
          assert.ok(!cardHtml(item).includes("data-workflow-reference"));
          assert.match(buildRadarShortlist([item]).text,/Workflow reference.*document to narration/i);
          assert.match(buildRadarShortlist([item]).text,/#tools\\?v=1&filter=workflow%3Anarration/);
          assert.equal(JSON.stringify(item),original);
        """)

    def test_explicit_visit_and_return_preserve_view_and_comparison_state(self):
        self.check("""
          const item={id:"F-1",sourceName:"Publisher",sourceUrl:"https://example.test/a",headline:"Speech synthesis"};
          const key=compareKey(item);
          state.tools=[{id:"piper",name:"Piper"}];state.findings=[item];
          state.filters={...state.filters,search:"voice",task:"tts"};state.sort="newest";state.layout="list";
          state.compareMode=true;state.compareKeys=[key];state.page="radar";activePageAnchor="findings";
          const before=JSON.stringify([state.filters,state.sort,state.layout,state.compareKeys,state.compareMode]);
          const nodes=new Map();
          document.getElementById=id=>{if(!nodes.has(id))nodes.set(id,{hidden:true,textContent:""});return nodes.get(id)};
          let target="";go=hash=>{target=hash};
          assert.equal(startWorkflowVisit(key,"workflow:narration","comparison"),true);
          assert.match(target,/^tools\\?v=1&filter=workflow%3Anarration$/);
          assert.equal(workflowVisit.route,"findings");
          activePageAnchor="tools";renderWorkflowReturnPanel();
          assert.equal(byId("workflowReturnPanel").hidden,false);
          assert.match(byId("workflowReturnNote").textContent,/Speech synthesis/);
          state.tools=[];renderWorkflowReturnPanel();
          assert.match(byId("workflowReturnNote").textContent,/changed in this edition/);
          state.findings=[];renderWorkflowReturnPanel();
          assert.match(byId("workflowReturnNote").textContent,/no longer uniquely retained/);
          returnFromWorkflow();
          assert.equal(target,"findings");assert.equal(workflowVisit,null);
          assert.equal(workflowResume.key,key);
          assert.equal(JSON.stringify([state.filters,state.sort,state.layout,state.compareKeys,state.compareMode]),before);
        """)

    def test_shareable_reference_drops_query_and_unrelated_fragment(self):
        self.check("""
          globalThis.window={location:{href:"https://example.test/Franky-Frontier-Web/?private=hidden#radar?search=old"}};
          const fragment=makeSharedFragment("tools",{filter:"workflow:narration"});
          const href=workflowReferenceCopyUrl(fragment);
          assert.equal(href,"https://example.test/Franky-Frontier-Web/"+fragment);
          assert.doesNotMatch(href,/private|search=old/);
          state.tools=[{id:"piper",name:"Piper"}];
          const item={id:"F-1",sourceName:"Publisher",sourceUrl:"https://example.test/a",headline:"Speech synthesis"};
          assert.match(workflowReferenceMarkup(item,"detail"),/href="https:\\/\\/example.test\\/Franky-Frontier-Web\\/#tools/);
          assert.doesNotMatch(workflowReferenceMarkup(item,"detail"),/private|search=old/);
        """)
