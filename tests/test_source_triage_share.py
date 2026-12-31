"""Source health view links, exact recovery counts and stable status/clipboard."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class SourceTriageShare(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_strict_shared_source_identity_and_filters(self):
        self.check(r"""
          const values={query:"Hugging Face: MLX & models",exact:"1",issues:"1",eligibility:"paused",coverage:"archive-only",family:"Hugging Face",order:"history"};
          const place=parseViewHash(makeSharedFragment("sources",values));
          assert.equal(place.page,"sources");assert.equal(place.sharePage,"sources");
          assert.deepEqual(place.shared,values);
          assert.deepEqual(parseViewHash("#sources"),{page:"sources",anchor:""});
          for(const hash of ["#sources?v=2","#sources?v=1&exact=1","#sources?v=1&query=%20%20&exact=1",
            "#sources?v=1&issues=0","#sources?v=1&coverage=garbage","#sources?v=1&family=foo&family=bar",
            "#sources?v=1&order=unknown","#sources?v=1&query=%00","#sources?v=1&scope=all","#sources?v=1&query="+"a".repeat(257)]){
            assert.equal(parseViewHash(hash).invalidView,true,hash);
          }
        """)

    def test_prospective_counts_and_recovery_respect_exact_identity(self):
        self.check(r"""
          const now=Date.parse("2026-12-30T20:00:00Z");
          const rows=[
            {name:"Alpha",status:"ok",configured_family:"Family"},
            {name:"Alpha News",status:"circuit_open",configured_family:"Family"},
            {name:"Beta",status:"offline",configured_family:"Other"}];
          const evidence=new Map([["Alpha",{group:"latest"}],["Alpha News",{group:"archive-only"}],["Beta",{group:"archive-only"}]]);
          const filters={query:"Alpha",exact:true,issues:true,eligibility:"",coverage:"",family:"Family",order:"older"};
          assert.deepEqual(sourceHealthFacetCounts(rows,filters,now,evidence),{all:1,attention:0});
          assert.deepEqual(sourceHealthRecoveryChoices(rows,filters,now,evidence),[
            {key:"query",label:"publisher name",count:1},{key:"issues",label:"attention only",count:1}]);
          assert.match(sourceHealthRecoveryMarkup(rows,filters,now,evidence),/Clear attention only \(1\)/);
          assert.equal(sourceHealthRecoveryMarkup(rows,{...filters,issues:false},now,evidence),"");
          assert.deepEqual(sourceHealthFacetCounts(rows,{...filters,exact:false},now,evidence),{all:2,attention:1});
          const missing={...filters,query:"Missing",coverage:"none"};
          assert.match(sourceHealthRecoveryMarkup(rows,missing,now,evidence),/No single filter removal/);
          assert.equal(sourceHealthRecoveryMarkup([],missing,now,evidence),"");
        """)

    def test_attention_breakdown_distinguishes_unchecked_sources_from_observed_issues(self):
        self.check(r"""
          const rows=[{status:"ok"},{status:"not_modified"},{status:"error"},{status:"empty"},
            {status:"robots_blocked"},{status:"offline"},{status:"circuit_open"},
            {status:"not_checked"},{status:""},{status:"constructor"}];
          assert.deepEqual(sourceAttentionBreakdown(rows),{failedOrBlocked:3,pausedOrOffline:2,unconfirmed:3,partial:0});
          assert.equal(sourceHealthCounts(rows).attention,8);
          assert.match(sourceAttentionSummary(rows),/3 failed, unreadable or robots-blocked/);
          assert.match(sourceAttentionSummary(rows),/2 paused or offline/);
          assert.match(sourceAttentionSummary(rows),/3 without recognized check status/);
        """)

    def test_copy_source_exact_omits_other_view_constraints(self):
        self.check(r"""
          const status={hidden:true,textContent:""};
          const field={hidden:true,value:"",focus(){this.focused=true},select(){this.selected=true}};
          const pressed=id=>({getAttribute(){return id==="sourceIssues"?"true":"false"}});
          const controls={sourcesShareStatus:status,sourcesShareLink:field,sourceIssues:pressed("sourceIssues"),
            sourceEligibilityFilter:{value:"paused"},sourceCoverageFilter:{value:"archive-only"},sourceFamilyFilter:{value:"Family"},sourceOrder:{value:"history"}};
          document.getElementById=id=>controls[id]||null;
          document.activeElement={};
          global.window={location:{href:"https://example.test/repo/?tracking=skip#sources"}};
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{}}});
          state.page="sources";state.sourceHealthQuery="unrelated";state.sourceHealthExact=false;
          assert.deepEqual(currentSharedValues("sources"),{query:"unrelated",exact:"",issues:"1",eligibility:"paused",coverage:"archive-only",family:"Family",order:"history"});
          (async()=>{
             await copySharedView("sources",{query:"Alpha",exact:"1"});
             assert.match(status.textContent,/publisher/);
             assert.deepEqual(parseViewHash(new URL(field.value).hash).shared,{query:"Alpha",exact:"1"});
             assert.equal(state.sourceHealthQuery,"unrelated");
             assert.equal(field.value.includes("tracking"),false);
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_stale_source_clipboard_completion_does_not_restore_old_link(self):
        self.check(r"""
          let reject;
          const status={hidden:true,textContent:""},field={hidden:true,value:"",focus(){throw Error("stale focus")},select(){}};
          document.getElementById=id=>id==="sourcesShareStatus"?status:id==="sourcesShareLink"?field:null;
          document.activeElement={};
          global.window={location:{href:"https://example.test/repo/#sources"}};
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{writeText:()=>new Promise((_,fail)=>reject=fail)}}});
          state.page="sources";
          (async()=>{
            const copy=copySharedView("sources",{query:"Old",exact:"1"});
            clearSourceShareFeedback();
            reject(Error("clipboard unavailable"));
            await copy;
            assert.equal(status.hidden,true);assert.equal(field.value,"");
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)
