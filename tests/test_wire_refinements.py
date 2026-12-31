"""Collapsed Wire refinements expose exact active selectors and independent clearing."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class WireRefinements(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_active_refinements_are_distinct_from_primary_filters(self):
        self.check("""
          const facets=wireRefinementFacets({source:"<Feed>",family:"Publisher",eventType:"release",scored:true,watched:true,observed:true,desk:"Industry",task:"coding"});
          assert.deepEqual(facets.map(x=>x.key),["eventType","family","source","scored","watched","observed"]);
          assert.match(facets[0].label,/release/i);
          assert.equal(wireRefinementFacets({task:"coding",desk:"Industry"}).length,0);
          const html=wireRefinementMarkup(facets);
          assert.match(html,/data-remove-wire-facet="source"/);assert.match(html,/&lt;Feed&gt;/);assert.doesNotMatch(html,/<Feed>/);
        """)

    def test_clear_one_refinement_preserves_task_date_desk_and_other_toggles(self):
        self.check("""
          const controls=Object.fromEntries(["wireEventType","wireFamily","wireSource","wireScored","wireWatched","wireObserved","wireTask","wirePeriod","wireDesk"].map(id=>[id,{
            value:"active",pressed:"true",getAttribute(){return this.pressed},setAttribute(key,value){this.pressed=value}
          }]));
          document.getElementById=id=>controls[id];
          let resets=0,renders=0;resetWireCount=()=>resets++;renderDesks=()=>renders++;
          state.wireObservationOrder="latest";
          assert(clearWireRefinement("source"));
          assert.equal(controls.wireSource.value,"");assert.equal(controls.wireFamily.value,"active");
          assert.equal(controls.wireTask.value,"active");assert.equal(controls.wirePeriod.value,"active");assert.equal(controls.wireDesk.value,"active");
          assert.equal(controls.wireScored.pressed,"true");
          assert(clearWireRefinement("observed"));assert.equal(state.wireObservationOrder,"event");
          state.wireObservationOrder="capture";controls.wireObserved.pressed="true";assert(clearWireRefinement("observed"));assert.equal(state.wireObservationOrder,"capture");
          assert.equal(controls.wireWatched.pressed,"true");
          assert.equal(clearWireRefinement("task"),false);
          assert.equal(resets,3);assert.equal(renders,3);
        """)
