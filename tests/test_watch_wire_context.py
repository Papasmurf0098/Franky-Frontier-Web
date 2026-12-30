"""Exact same-publisher Watchlist links do not guess from an incomplete archive."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class WatchWireContext(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_latest_match_and_archive_unknown_are_distinct(self):
        self.check("""
          const a={id:"a",sourceUrl:"https://x.test/a",sourceLead:"Publisher"};
          const b={id:"b",sourceUrl:"https://x.test/b",sourceLead:"Publisher"};
          const c={id:"c",sourceUrl:"https://x.test/a",sourceLead:"Other"};
          state.headlines=[{url:a.sourceUrl,sourceName:"Publisher",headline:"A"}];
          assert.equal(watchWireState(a).group,"linked");
          assert.equal(watchWireState(b).group,"unknown");
          assert.equal(watchWireState(c).group,"unknown");
          state.wireAll=[...state.headlines,{url:b.sourceUrl,sourceName:"Publisher",headline:"B"}];
          assert.equal(watchWireState(b).group,"linked");
          assert.equal(watchWireState(c).group,"unlinked");
          assert.equal(watchWireState({sourceUrl:"https://x.test/a"}).group,"unknown");
          assert.equal(watchWireState({sourceUrl:"javascript:alert(1)",sourceLead:"Publisher"}).group,"unknown");
          assert.equal(watchWireState({sourceUrl:"https://x.test/absent",sourceLead:"Publisher"}).group,"unlinked");
          state.wireAll=[{url:a.sourceUrl,sourceName:"Other"},{url:a.sourceUrl,sourceName:"Publisher"}];
          assert.equal(watchWireState(a).group,"unknown");
          assert.equal(watchWireLink(a),"");
        """)

    def test_wire_facet_counts_account_for_other_watch_filters(self):
        self.check("""
          const a={id:"a",item:"Alpha",category:"Momentum",sourceUrl:"https://x.test/a",sourceLead:"P",lastReviewed:"2026-12-25"};
          const b={id:"b",item:"Alpha",category:"Momentum",sourceUrl:"https://x.test/b",sourceLead:"P",lastReviewed:"2026-12-01"};
          const c={id:"c",item:"Alpha",category:"Confirmation Gap",sourceUrl:"https://x.test/c",sourceLead:"P",lastReviewed:"2026-11-27"};
          state.asOf=Date.parse("2026-12-30T15:00:00Z");
          state.headlines=[{url:a.sourceUrl,sourceName:"P"}];
          state.findingsByUrl=indexFindings([{id:"fa",sourceUrl:a.sourceUrl}]);
          let out=selectWatchRows([a,b,c],{query:"alpha",category:"Momentum",wire:"unknown",radar:"unlinked"});
          assert.deepEqual(out.matches.map(x=>x.id),["b"]);
          assert.equal(out.wireCounts.get("unknown"),1);
          assert.equal(out.categoryTotal,2);
          assert.equal(out.linkedCount,0);assert.equal(out.unlinkedCount,1);
          state.wireAll=[...state.headlines,{url:b.sourceUrl,sourceName:"P"}];
          out=selectWatchRows([a,b,c],{wire:"linked",radar:"unlinked"});
          assert.deepEqual(out.matches.map(x=>x.id),["b"]);
          assert.equal(out.wireCounts.get("unlinked"),1);
          assert.equal(out.categoryTotal,1);
          assert.equal(out.reviewCounts.get("month"),1);
          assert.equal(out.reviewCounts.get("older")||0,0);
        """)

    def test_exact_record_link_round_trip_never_uses_title_similarity(self):
        self.check("""
          const watch={id:"a",item:"Same title",sourceUrl:"https://x.test/a",sourceLead:"P"};
          state.headlines=[{url:watch.sourceUrl,sourceName:"P",headline:"Renamed"}];
          assert.match(watchCard(watch),/View matching Wire headline/);
          let link=watchWireLink(watch);
          let values=parseViewHash(link).shared;
          assert.equal(values.recordUrl,watch.sourceUrl);assert.equal(values.recordSource,"P");
          assert.equal(values.scope,undefined);
          assert.ok(parseViewHash("#timeline?v=1&recordUrl=https%3A%2F%2Fx.test%2Fa").invalidView);
          assert.ok(parseViewHash("#timeline?v=1&recordUrl=javascript%3Aalert%281%29&recordSource=P").invalidView);
          assert.equal(watchWireLink({...watch,sourceLead:"Other"}),"");
          state.wireAll=[...state.headlines,{url:"https://x.test/older",sourceName:"P",headline:"Older"}];
          values=parseViewHash(watchWireLink({...watch,sourceUrl:"https://x.test/older"})).shared;
          assert.equal(values.scope,"all");
          const rows=[{url:"https://x.test/a",sourceName:"P",headline:"A"},
                      {url:"https://x.test/a",sourceName:"Other",headline:"A"},
                      {url:"https://x.test/b",sourceName:"P",headline:"A"}];
          assert.deepEqual(selectWireRows(rows,{recordUrl:watch.sourceUrl,recordSource:"P"}).pool,[rows[0]]);
        """)

    def test_context_load_reuses_archive_without_switching_wire_scope(self):
        self.check("""
          const elements={wireScope:{},wireScopeNote:{},watchArchive:{},watchArchiveNote:{}};
          document.getElementById=id=>elements[id];
          renderDesks=()=>{};
          state.meta={generatedAt:"2026-11-04T12:00:00Z",latestRunId:"run",repository:"owner/repo"};
          state.headlines=normalizeHeadlines([{url:"https://x.test/base",headline:"Base",desk:"Industry",source_name:"P"}]);
          let calls=0;
          global.fetch=async()=>{calls++;return {ok:true,json:async()=>({schema_version:1,generated_at:state.meta.generatedAt,
            latest_run_id:"run",repository:"owner/repo",base_count:1,total_count:2,headlines:[{url:"https://x.test/older",headline:"Older",desk:"Industry",source_name:"P"}]})}};
          (async()=>{
            await expandWire(false);
            assert.equal(state.wireFull,false);
            assert.equal(wireHeadlines().length,1);
            assert.equal(watchWireState({sourceUrl:"https://x.test/older",sourceLead:"P"}).group,"linked");
            assert.match(elements.watchArchiveNote.textContent,/2 retained headlines checked/);
            await expandWire();
            assert.equal(state.wireFull,true);assert.equal(calls,1);
            useLatestWire();
            assert.equal(state.wireFull,false);assert.equal(state.wireAll.length,2);
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_context_failure_and_cancellation_never_claim_absence(self):
        self.check("""
          const elements={wireScope:{},wireScopeNote:{},watchArchive:{},watchArchiveNote:{}};
          document.getElementById=id=>elements[id];renderDesks=()=>{};
          state.meta={generatedAt:"2026-11-04T12:00:00Z",latestRunId:"run",repository:"owner/repo"};
          const watch={sourceUrl:"https://x.test/older",sourceLead:"P"};
          global.fetch=async()=>({ok:false,status:404});
          (async()=>{
            await expandWire(false);
            assert.equal(watchWireState(watch).group,"unknown");
            assert.match(elements.watchArchiveNote.textContent,/unavailable/);
            let resolve;
            global.fetch=async()=>await new Promise(r=>resolve=r);
            const job=expandWire(false);useLatestWire();
            resolve({ok:true,json:async()=>({schema_version:1,generated_at:state.meta.generatedAt,latest_run_id:"run",
              repository:"owner/repo",base_count:0,total_count:1,headlines:[{url:watch.sourceUrl,source_name:"P",headline:"Older"}]})});
            await job;
            assert.equal(state.wireAll,null);
            assert.equal(watchWireState(watch).group,"unknown");
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)
