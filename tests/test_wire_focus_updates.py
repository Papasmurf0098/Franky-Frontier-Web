"""Periodic refreshes do not destroy a focused Wire story."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class WireFocusUpdates(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_unchanged_markup_is_not_replaced_and_changed_focus_restores_exact_key(self):
        self.check("""
            const part=(key,value)=>({getAttribute(name){return name===key?value:null},focus(){document.activeElement=this}});
            let writes=0, children=[];
            const first=part("href","https://a.test/story?one"), other=part("href","https://a.test/story?two");
            const next=part("href","https://a.test/story?one"), lookalike=part("href","https://b.test/story?one");
            const grid={contains(node){return children.includes(node)},querySelectorAll(){return children},
              set innerHTML(value){writes++;children=value==="first"?[first,other]:[lookalike,next];document.activeElement=null}};
            els.deskGrid=grid;
            document.getElementById=id=>({focus(){throw Error("unexpected fallback")}});
            writeWireMarkup("first");first.focus();
            writeWireMarkup("first");
            assert.equal(writes,1);assert.equal(document.activeElement,first);
            writeWireMarkup("changed");
            assert.equal(writes,2);assert.equal(document.activeElement,next);
        """)

    def test_removed_story_uses_heading_not_another_story(self):
        self.check("""
            let focused=false;
            const old={getAttribute(name){return name==="data-watch-detail"?"w1":null}};
            const unrelated={getAttribute(name){return name==="data-watch-detail"?"w2":null},focus(){throw Error("wrong story")}};
            let children=[old];document.activeElement=old;
            els.deskGrid={contains(node){return children.includes(node)},querySelectorAll(){return children},
              set innerHTML(value){children=[unrelated];document.activeElement=null}};
            document.getElementById=id=>({focus(){assert.equal(id,"desksTitle");focused=true}});
            writeWireMarkup("changed");
            assert.equal(focused,true);
        """)
