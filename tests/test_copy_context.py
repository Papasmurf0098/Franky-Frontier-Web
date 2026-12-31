"""Delayed clipboard requests cannot revive stale output or steal focus."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class CopyContext(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_shared_view_stale_after_filter_change_and_newer_copy(self):
        self.check(r"""
          const status={hidden:true,textContent:""},field={hidden:true,value:"",focus(){throw Error("stale focus")},select(){}};
          document.getElementById=id=>id==="toolsShareStatus"?status:id==="toolsShareLink"?field:null;
          global.window={location:{href:"https://x.test/#tools"}};
          const requests=[];
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{writeText:()=>new Promise((yes,no)=>requests.push({yes,no}))}}});
          state.page="tools";state.toolQuery="Old";
          (async()=>{
            const old=copySharedView("tools");
            state.toolQuery="New";updateViewCopyContext("tools");
            const newer=copySharedView("tools");
            requests[1].yes();await newer;requests[0].no(Error("denied"));await old;
            assert.match(status.textContent,/copied/);assert.equal(field.value,"");
            state.toolQuery="changed";updateViewCopyContext("tools");
            assert.ok(status.hidden&&field.hidden);
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_shortlist_stale_filter_and_comparison_content(self):
        self.check(r"""
          const status={hidden:true,textContent:""},field={hidden:true,value:"",focus(){throw Error("stale focus")},select(){}};
          document.getElementById=id=>id==="radarShortlistStatus"?status:id==="radarShortlistText"?field:null;
          const requests=[];
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{writeText:()=>new Promise((yes,no)=>requests.push({yes,no}))}}});
          state.page="radar";state.findings=[{id:"a",headline:"Old lead",summary:"Old evidence",sourceName:"P",sourceUrl:"https://x.test/a",priority:"High",score:4}];
          (async()=>{
            const old=copyRadarShortlist();state.filters.search="different";updateRadarCopyContext();
            requests[0].no(Error("denied"));await old;assert.ok(status.hidden&&field.hidden);
            state.filters.search="";state.compareMode=true;state.compareKeys=[compareKey(state.findings[0])];
            const comparison=copyRadarShortlist(comparedRows());
            state.findings=[{...state.findings[0],summary:"Changed evidence"}];updateRadarCopyContext();
            requests[1].yes();await comparison;assert.ok(status.hidden&&field.hidden);
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_valid_fallback_does_not_move_focus_after_user_moves(self):
        self.check(r"""
          const status={hidden:true,textContent:""},field={hidden:true,value:"",focus(){throw Error("stolen focus")},select(){}};
          document.getElementById=id=>id==="toolsShareStatus"?status:id==="toolsShareLink"?field:null;
          global.window={location:{href:"https://x.test/#tools"}};
          let reject;
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{writeText:()=>new Promise((_,no)=>reject=no)}}});
          state.page="tools";document.activeElement={};state.toolQuery="Model";
          (async()=>{
            const copy=copySharedView("tools");document.activeElement={};reject(Error("denied"));await copy;
            assert.match(status.textContent,/manually/);assert.equal(parseViewHash(new URL(field.value).hash).shared.query,"Model");
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_workflow_checklist_exact_visible_guides_and_reference_safety(self):
        self.check(r"""
          state.toolFilter="workflow:narration";state.toolQuery="";
          state.tools=[
            {id:"docling",name:"Docling",why:"Document conversion",officialUrl:"https://x.test/doc",references:[{label:"EPUB",url:"https://x.test/epub"},{label:"Bad",url:"javascript:alert(1)"}]},
            {id:"llm-cli",name:"LLM CLI",why:"Prompts",officialUrl:"https://x.test/llm"},
            {id:"unrelated",name:"Other",why:"Unrelated"}
          ];
          const out=buildWorkflowChecklist();
          assert.equal(out.count,2);
          assert.match(out.text,/Convert source document/);
          assert.match(out.text,/https:\/\/x.test\/epub/);
          assert.match(out.text,/not a tested pipeline/);
          assert.doesNotMatch(out.text,/Other|javascript/);
          state.toolQuery="private missing";
          assert.equal(buildWorkflowChecklist().count,0);
          state.toolFilter="";assert.equal(buildWorkflowChecklist().count,0);
        """)

    def test_radar_anchor_navigation_invalidates_nested_copy_feedback(self):
        self.check(r"""
          const nodes=new Map();
          document.getElementById=id=>{
            if(!nodes.has(id))nodes.set(id,{hidden:false,textContent:"Old",value:"Old",scrollIntoView(){}});
            return nodes.get(id);
          };
          document.querySelectorAll=()=>[];
          layoutTicker=()=>{};
          global.window={scrollTo(){}};
          state.page="radar";activePageAnchor="tools";
          viewCopyRequests.set("tools",{signature:"old"});
          showPage("radar","watchlist");
          assert.ok(!viewCopyRequests.has("tools"));
          for(const field of ["toolsShareLink","workflowChecklistText","toolCompareNotesText","watchChecklistText","radarShortlistText"]){
            assert.ok(byId(field).hidden);assert.equal(byId(field).value,"");
          }
          assert.equal(state.page,"radar");assert.equal(activePageAnchor,"watchlist");
        """)

    def test_workflow_copy_stale_after_filtered_text_or_anchor_departure(self):
        self.check(r"""
          const status={hidden:true,textContent:""},field={hidden:true,value:"",focus(){throw Error("stale focus")},select(){}};
          document.getElementById=id=>id==="workflowChecklistStatus"?status:id==="workflowChecklistText"?field:null;
          let reject;
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{writeText:()=>new Promise((_,no)=>reject=no)}}});
          state.page="radar";state.toolFilter="workflow:narration";
          state.tools=[{id:"docling",name:"Docling",why:"Original",officialUrl:"https://x.test"}];
          (async()=>{
            const copy=copyWorkflowChecklist();
            state.tools[0].why="Changed";updateWorkflowCopyContext();
            reject(Error("denied"));await copy;assert.ok(status.hidden&&field.hidden);
            const next=copyWorkflowChecklist();clearWorkflowCopyFeedback();reject(Error("denied"));await next;
            assert.ok(status.hidden&&field.hidden);
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)
