"""Reading choices are transient exact URL/publisher identities, not reconstructed headlines."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class WirePicks(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_bounded_selection_and_missing_snapshot_rows(self):
        self.check("""
          const rows=Array.from({length:11},(_,i)=>({url:"https://example.test/"+i,sourceName:"A",headline:"Headline "+i,date:"2026-12-29"}));
          state.headlines=rows;state.wireAll=null;state.filters.search="private text";
          const first=wirePickKey(rows[0]);
          assert.equal(toggleWirePick(first),false);
          state.wirePickMode=true;
          for(const row of rows.slice(0,10))assert(toggleWirePick(wirePickKey(row)));
          assert.equal(toggleWirePick(wirePickKey(rows[10])),false);
          assert.match(state.wirePickNotice,/remove one/i);
          assert.equal(state.wirePickKeys.length,10);
          assert.equal(wirePickKey({url:"javascript:alert(1)",sourceName:"A"}),"");
          assert.equal(wirePickKey({url:"https://example.test/a",sourceName:""}),"");
          state.headlines=[rows[0],{...rows[1],sourceName:"B"},...rows.slice(2)];
          const chosen=wirePickedRows();
          assert.equal(chosen[0].item.headline,"Headline 0");assert.equal(chosen[1].item,null);
          state.wireAll=rows;assert.equal(wirePickedRows()[1].item.headline,"Headline 1");
          assert(toggleWirePick(first));assert.equal(state.wirePickKeys.length,9);
          assert.equal(state.filters.search,"private text");
        """)

    def test_selected_copy_preserves_choice_order_marks_unavailable_and_omits_query(self):
        self.check(r"""
          const a={url:"https://example.test/a",sourceName:"A",headline:"<script>First",date:"2026-12-29"};
          const b={url:"https://example.test/b",sourceName:"B",headline:"Second",capturedAt:"2026-12-30T10:00:00Z"};
          const c={url:"https://example.test/c",sourceName:"C",headline:"Third"};
          state.headlines=[a,b];state.wireAll=null;state.wirePickMode=true;
          state.wirePickKeys=[wirePickKey(b),wirePickKey(c),wirePickKey(a)];
          state.filters.search="private query";
          const out=buildChosenWireList();
          assert.equal(out.count,3);assert.equal(out.available,2);
          assert.match(out.text,/selection order/i);
          assert.match(out.text,/Source event date unknown.*First seen/);
          assert.match(out.text,/Selected record unavailable in current loaded data/i);
          assert.match(out.text,/https:\/\/example.test\/c/);
          assert(out.text.indexOf("Second")<out.text.indexOf("https://example.test/c"));
          assert(out.text.indexOf("https://example.test/c")<out.text.indexOf("https://example.test/a"));
          assert.doesNotMatch(out.text,/private query|<script>|Third/);
          const markup=wirePickButton(b);
          assert.match(markup,/aria-pressed="true"/);assert.match(markup,/data-wire-pick=/);
          state.wirePickMode=false;assert.equal(wirePickButton(b),"");
        """)

    def test_delayed_copy_cannot_restore_old_chosen_list(self):
        self.check("""
          const a={url:"https://example.test/a",sourceName:"A",headline:"First"},b={url:"https://example.test/b",sourceName:"B",headline:"Second"};
          state.page="wire";state.wirePickMode=true;state.headlines=[a,b];state.wirePickKeys=[wirePickKey(a)];
          const status={textContent:""},field={hidden:true,value:"",focus(){},select(){}},output={hidden:true};
          document.getElementById=id=>id==="wirePickCopyStatus"?status:id==="wirePickText"?field:output;
          let reject;
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{writeText:()=>new Promise((_,r)=>reject=r)}}});
          (async()=>{
            const pending=copyChosenWireList();
            state.wirePickKeys=[wirePickKey(b)];
            reject(new Error("Clipboard unavailable"));await pending;
            assert(field.hidden);assert.equal(field.value,"");
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_review_button_only_for_selected_exact_headline(self):
        self.check("""
          const a={url:"https://example.test/a",sourceName:"A",headline:"First"},b={url:"https://example.test/b",sourceName:"B",headline:"Second"};
          state.wirePickMode=true;state.headlines=[a,b];state.wirePickKeys=[wirePickKey(a)];
          assert.match(wirePickButton(a),/data-wire-pick-jump=/);
          assert.doesNotMatch(wirePickButton(b),/data-wire-pick-jump=/);
        """)

    def test_chosen_review_has_separate_safe_original_link_and_remove_action(self):
        self.check(r"""
          const row={url:"https://example.test/article",sourceName:"A <source>",headline:"<script>Title"};
          const key=wirePickKey(row),identity=parseWirePickKey(key);
          const html=wirePickedMarkup([{key,identity,item:row}]);
          assert.match(html,/data-wire-pick-origin=/);
          assert.match(html,/href="https:\/\/example.test\/article"/);
          assert.match(html,/data-remove-wire-pick=/);
          assert.match(html,/Remove/);assert.doesNotMatch(html,/<script>|<source>/);
          const missing=wirePickedMarkup([{key,identity,item:null}]);
          assert.match(missing,/Unavailable in current loaded data/);
          assert.match(missing,/Original selected link/);
          assert.doesNotMatch(missing,/Title/);
          const bad=wirePickedMarkup([{key:"malformed",identity:{url:"javascript:alert(1)",source:"A"},item:null}]);
          assert.doesNotMatch(bad,/href="javascript/);
        """)
