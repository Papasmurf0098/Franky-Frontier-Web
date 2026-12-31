"""Background data updates must not lose the opener of a modal detail."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class DetailReturnFocus(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_opener_preferred_and_replacement_scoped_to_page(self):
        self.check("""
            state.page="wire";
            const control=(id,connected=true,hidden=false)=>({
                isConnected:connected, getAttribute:name=>name==="data-finding"?id:null,
                closest(sel){return sel.includes("deskGrid")?{id:"deskGrid"}:hidden?{}:null}
            });
            const old=control("a"), same=control("a"), other=control("b"), hidden=control("a",true,true);
            const record=captureDetailReturn(old);
            assert.equal(record.page,"wire");assert.equal(record.regionId,"deskGrid");
            const heading={isConnected:true,closest:()=>null};
            document.getElementById=id=>id==="deskGrid"?{querySelectorAll:()=>[other,hidden,same]}:heading;
            document.querySelector=()=>({querySelectorAll:()=>[other,same]});
            assert.equal(detailReturnTarget(record),old);
            old.isConnected=false;
            assert.equal(detailReturnTarget(record),same);
            document.getElementById=id=>id==="deskGrid"?{querySelectorAll:()=>[other,hidden]}:heading;
            document.querySelector=()=>({querySelectorAll:()=>[other,hidden]});
            assert.equal(detailReturnTarget(record),heading);
            state.page="radar";
            assert.equal(detailReturnTarget(record),null);
        """)

    def test_existing_focus_outside_dialog_is_not_overridden(self):
        self.check("""
            const body={};const active={};const dialog={open:false,contains:()=>false};
            document.body=body;document.activeElement=active;
            assert.equal(shouldRestoreDetailFocus(dialog),false);
            document.activeElement=body;
            assert.equal(shouldRestoreDetailFocus(dialog),true);
            dialog.open=true;
            assert.equal(shouldRestoreDetailFocus(dialog),false);
        """)
