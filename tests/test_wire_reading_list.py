"""Explicit bounded Wire reading list; no scoring, query text, or outside requests."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class WireReadingList(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_copy_uses_exact_match_order_scope_and_honest_dates(self):
        self.check(r"""
          const rows=Array.from({length:12},(_,i)=>({url:"https://example.test/"+i,headline:"Headline "+i,sourceName:"Example",publishedAt:"2026-12-30T12:00:00Z",laterObservedAt:"2026-12-30T15:00:00Z"}));
          rows[0]={url:"javascript:alert(1)",headline:"<script>First",sourceName:"Example",capturedAt:"2026-12-30T10:00:00Z"};
          rows[1].publishedAt="";rows[1].date="2026-12-29";
          const out=buildWireReadingList({rows,total:12,scope:"retained",order:"observation",snapshot:"2026-12-30T16:00:00Z",search:"private query"});
          assert.equal(out.count,10);assert.equal(out.total,12);
          assert.match(out.text,/10 of 12 matching/);assert.match(out.text,/retained Wire/i);assert.match(out.text,/observation order/i);
          assert.match(out.text,/Source event date unknown.*First seen: 2026-12-30T10:00:00Z/);
          assert.match(out.text,/Recorded source date: 2026-12-29.*time not supplied/);
          assert.match(out.text,/Last recorded observation: 2026-12-30T15:00:00Z/);
          assert.match(out.text,/https:\/\/example.test\/9/);
          assert.match(out.text,/not verified or ranked/i);
          assert.doesNotMatch(out.text,/private query|Headline 10|javascript:alert|<script>/);
          assert.match(buildWireReadingList({rows:[{headline:"Undated",sourceName:"Source"}],total:1,scope:"latest",order:"capture"}).text,/source event and first capture unknown/i);
        """)

    def test_copy_fallback_is_explicit_and_cleared_when_matching_pool_changes(self):
        self.check("""
          state.page="wire";
          const button={disabled:true,textContent:""},status={hidden:true,textContent:""},
            field={hidden:true,value:"",focus(){},select(){this.selected=true}};
          document.getElementById=id=>id==="copyWireReadingList"?button:id==="wireReadingStatus"?status:field;
          const row={url:"https://example.test/a",sourceName:"A",headline:"Stored headline"};
          const context={scope:"latest",order:"event",snapshot:"2026-12-30T16:00:00Z"};
          updateWireReadingList([row],context);
          assert.equal(button.disabled,false);assert.match(button.textContent,/1/);
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{}}});
          (async()=>{
            assert(field.hidden);await copyWireReadingList();
            assert(field.selected);assert.match(status.textContent,/manually/);assert.match(field.value,/Stored headline/);
            updateWireReadingList([row],context);assert.equal(field.hidden,false);
            updateWireReadingList([],context);assert.equal(button.disabled,true);assert(field.hidden);assert.equal(field.value,"");
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_delayed_clipboard_failure_does_not_restore_old_list(self):
        self.check("""
          state.page="wire";
          const button={disabled:true,textContent:""},status={hidden:true,textContent:""},
            field={hidden:true,value:"",focus(){},select(){}};
          document.getElementById=id=>id==="copyWireReadingList"?button:id==="wireReadingStatus"?status:field;
          let reject;
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{writeText:()=>new Promise((_,r)=>reject=r)}}});
          const row={url:"https://example.test/a",sourceName:"A",headline:"Stored headline"};
          updateWireReadingList([row],{scope:"latest",order:"event"});
          (async()=>{
            const pending=copyWireReadingList();
            updateWireReadingList([],{scope:"latest",order:"event"});
            reject(new Error("Clipboard unavailable"));await pending;
            assert(field.hidden);assert.equal(field.value,"");
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)
