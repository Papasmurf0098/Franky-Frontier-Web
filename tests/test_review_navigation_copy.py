"""Review regressions: visible tools, pending full scope, delayed clipboard."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class ReviewNavigationCopy(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_visible_tools_from_any_radar_anchor_can_open_exact_workflow_task(self):
        self.check("""
          state.tools=[{id:"ollama",name:"Ollama"}];state.toolFilter="workflow:model-serving";
          state.findings=[{headline:"Text generation"}];state.headlines=[];state.wireAll=null;
          state.toolQuery="ollama";state.toolCompareMode=true;state.toolCompareIds=["ollama"];
          const before=JSON.stringify([state.toolFilter,state.toolQuery,state.toolCompareIds]);
          let target="";go=hash=>{target=hash};
          for(const anchor of ["","findings","watchlist","scan-memo","tools"]){
            state.page="radar";activePageAnchor=anchor;
            assert.ok(startWorkflowNews(state.toolFilter,"text-generation","radar"),anchor);
            assert.equal(target,"radar?v=1&task=text-generation");
            state.page="radar";activePageAnchor="findings";
            assert.ok(returnFromWorkflowNews());assert.equal(target,"tools");
            assert.equal(JSON.stringify([state.toolFilter,state.toolQuery,state.toolCompareIds]),before);
          }
          state.page="home";activePageAnchor="";
          assert.equal(startWorkflowNews(state.toolFilter,"text-generation","radar"),false);
        """)

    def test_share_pending_explicit_full_scope_not_background_load(self):
        self.check("""
          const nodes=new Map();
          document.getElementById=id=>{if(!nodes.has(id))nodes.set(id,{value:"",checked:true,getAttribute:()=>null});return nodes.get(id)};
          state.page="wire";state.timeline=true;state.wireFull=false;
          state.wireRun="";state.wireSince="";state.wireRecordUrl="";state.filters.search="MLX";
          byId("wireTask").value="tts";
          assert.equal(currentSharedValues("wire").scope,"");
          wireController={};wireLoadDisplay=false;
          assert.equal(currentSharedValues("wire").scope,"");
          wireLoadDisplay=true;
          const values=currentSharedValues("wire");assert.equal(values.scope,"all");
          assert.deepEqual(parseViewHash(makeSharedFragment("timeline",values)).shared,{task:"tts",scope:"all",search:"MLX"});
          wireController=null;wireLoadDisplay=false;
          assert.equal(currentSharedValues("wire").scope,"");
          state.wireFull=true;assert.equal(currentSharedValues("wire").scope,"all");
        """)

    def test_delayed_wire_fallback_keeps_user_focus_or_selects_if_unchanged(self):
        self.check("""
          const nodes=new Map(),button={id:"origin"},other={id:"other"};
          document.getElementById=id=>{if(!nodes.has(id))nodes.set(id,{hidden:true,textContent:"",value:"",focus(){document.activeElement=this},select(){this.selected=true}});return nodes.get(id)};
          state.page="wire";state.wirePickMode=true;
          const row={url:"https://example.test/a",sourceName:"Publisher",headline:"Stored"};
          state.headlines=[row];state.wirePickKeys=[wirePickKey(row)];
          updateWireReadingList([row],{scope:"latest",order:"event"});
          let reject;
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{writeText:()=>new Promise((_,r)=>reject=r)}}});
          (async()=>{
            for(const [copy,id] of [[copyWireReadingList,"wireReadingText"],[copyChosenWireList,"wirePickText"]]){
              const field=byId(id);document.activeElement=button;field.selected=false;
              let pending=copy();document.activeElement=other;reject(Error("denied"));await pending;
              assert.equal(document.activeElement,other);assert.equal(field.selected,false);
              assert(!field.hidden&&field.value.includes("Stored"));
              document.activeElement=button;pending=copy();reject(Error("denied"));await pending;
              assert.equal(document.activeElement,field);assert(field.selected);
            }
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_wire_departure_invalidates_pending_and_existing_copy_feedback(self):
        self.check("""
          const nodes=new Map();
          document.getElementById=id=>{if(!nodes.has(id))nodes.set(id,{hidden:true,textContent:"",value:"",focus(){throw Error("unexpected focus")},select(){},scrollIntoView(){}});return nodes.get(id)};
          document.querySelectorAll=()=>[];layoutTicker=()=>{};global.window={scrollTo(){}};
          state.page="wire";activePageAnchor="";state.wirePickMode=true;
          const row={url:"https://example.test/a",sourceName:"Publisher",headline:"Stored"};
          state.headlines=[row];state.wirePickKeys=[wirePickKey(row)];
          updateWireReadingList([row],{scope:"latest",order:"event"});
          let rejects=[];
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{writeText:()=>new Promise((_,r)=>rejects.push(r))}}});
          (async()=>{
            const a=copyWireReadingList(),b=copyChosenWireList();
            showPage("home","");
            rejects.forEach(r=>r(Error("denied")));await Promise.all([a,b]);
            for(const id of ["wireReadingText","wirePickText","wirePickOutput"])assert(byId(id).hidden);
            assert.equal(byId("wireReadingText").value,"");assert.equal(byId("wirePickText").value,"");
            assert.equal(state.wirePickKeys.length,1);
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)
