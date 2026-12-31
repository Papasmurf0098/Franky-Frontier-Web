"""Watchlist triage: saved priority, explicit review age, recovery and copy races."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class WatchTriage(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_priority_review_order_and_shared_view(self):
        self.check("""
          state.asOf=Date.parse("2026-12-30T12:00:00Z");
          const rows=[
            {id:"low",priority:"Low",lastReviewed:"2026-10-01"},
            {id:"recent",priority:"High",lastReviewed:"2026-12-29"},
            {id:"unknown-date",priority:"High",lastReviewed:"2026-12-31"},
            {id:"older",priority:"High",lastReviewed:"2026-11-01"},
            {id:"unknown",priority:"__proto__",lastReviewed:"2026-09-01"},
            {id:"medium",priority:"Medium",lastReviewed:"2026-12-01"}
          ];
          const sort="priority-review";
          assert.deepEqual(selectWatchRows(rows,{sort}).matches.map(x=>x.id),
            ["older","recent","unknown-date","medium","low","unknown"]);
          assert.equal(parseViewHash(makeSharedFragment("watchlist",{sort,scope:"latest"})).shared.sort,sort);
          state.watchlist=rows;state.watchFilters={...WATCH_DEFAULT_FILTERS,sort};
          assert.match(buildWatchChecklist().text,/Saved priority, oldest scanner review first/);
        """)

    def test_collapsed_card_exposes_recorded_priority_and_age_without_color(self):
        self.check("""
          state.asOf=Date.parse("2026-12-30T12:00:00Z");
          const summary=x=>watchCard(x).split("</summary>")[0];
          assert.match(summary({item:"Lead",priority:"High",lastReviewed:"2026-11-01"}),/Saved High priority.*Scanner review: 59 days ago/s);
          assert.match(summary({item:"Lead",priority:"High",lastReviewed:"2026-12-30"}),/Scanner review: today/);
          assert.match(summary({item:"Lead",priority:"bogus",lastReviewed:"2026-12-31"}),/Priority not recorded.*Scanner review: date unavailable/s);
        """)

    def test_recovery_counts_are_exact_and_preserve_unrelated_filters(self):
        self.check("""
          state.asOf=Date.parse("2026-12-30T12:00:00Z");
          const rows=[
            {id:"a",item:"alpha",priority:"High",category:"Momentum",lastReviewed:"2026-12-29"},
            {id:"b",item:"alpha",priority:"Low",category:"Momentum",lastReviewed:"2026-11-01"},
            {id:"c",item:"beta",priority:"High",category:"Momentum",lastReviewed:"2026-11-01"},
            {id:"d",item:"alpha",priority:"High",category:"Frontier Watch",lastReviewed:"2026-11-01"}
          ];
          const filters={...WATCH_DEFAULT_FILTERS,query:"alpha",category:"Momentum",priority:"High",review:"older",sort:"priority-review"};
          assert.equal(selectWatchRows(rows,filters).matches.length,0);
          const result=watchRecoveryChoices(rows,filters);
          assert.deepEqual(result.map(x=>[x.key,x.count]),[["query",1],["category",1],["priority",1]]);
          assert.equal(filters.query,"alpha");
          for(const row of result)assert.equal(selectWatchRows(rows,{...filters,[row.key]:""}).matches.length,row.count);
          const impossible={...filters,query:"nonsense",category:"Missing"};
          assert.ok(!watchRecoveryChoices(rows,impossible).length);
          assert.match(watchRecoveryMarkup(rows,impossible,0),/No single filter removal restores matches/);
          assert.match(watchRecoveryMarkup(rows,impossible,0),/data-watch-recover="all"/);
          assert.match(watchRecoveryMarkup(rows,filters,0),/Clear search [(]1[)]/);
          assert.equal(watchRecoveryMarkup(rows,filters,1),"");
          assert.deepEqual(watchRecoveryChoices(rows,{...filters,review:"recent"}),[]);
        """)

    def test_copy_race_cannot_expose_other_queue_or_steal_focus(self):
        self.check("""
          const nodes=new Map(); let focused=0, reject;
          document.getElementById=id=>{if(!nodes.has(id))nodes.set(id,{hidden:true,value:"",textContent:"",focus(){focused++},select(){}});return nodes.get(id);};
          Object.defineProperty(global,"navigator",{value:{clipboard:{writeText:()=>new Promise((_,bad)=>{reject=bad;})}},configurable:true});
          state.watchlist=[{id:"a",item:"alpha",priority:"High"}];
          updateWatchChecklistContext();
          const pending=copyWatchChecklist();
          state.watchFilters={...WATCH_DEFAULT_FILTERS,query:"missing"};
          updateWatchChecklistContext();
          reject(new Error("clipboard denied"));
          pending.then(()=>{
            assert.equal(byId("watchChecklistText").hidden,true);
            assert.equal(byId("watchChecklistText").value,"");
            assert.equal(byId("watchChecklistStatus").hidden,true);
            assert.equal(focused,0);
          }).catch(e=>{ console.error(e);process.exitCode=1; });
        """)

    def test_active_chips_are_removable_and_do_not_repeat_private_search(self):
        self.check("""
          const filters={...WATCH_DEFAULT_FILTERS,query:"private <search>",category:"<bad>",priority:"High",
            radar:"linked",wire:"unknown",review:"older",sort:"priority-review",sinceRun:"FF-2026-11-01-000000"};
          const html=watchActiveMarkup(filters);
          assert.match(html,/data-watch-recover="query".*Search applied/);
          assert.match(html,/&lt;bad&gt;/);
          assert.match(html,/Saved priority: High/);
          assert.match(html,/Over 30 days/);
          assert.match(html,/Saved priority, oldest scanner review first/);
          assert.doesNotMatch(html,/private|<bad>|data-watch-recover="sinceRun"/);
          assert.equal(watchActiveMarkup(WATCH_DEFAULT_FILTERS),"");
        """)
