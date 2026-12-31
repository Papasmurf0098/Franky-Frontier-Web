"""A readable, copyable briefing for exactly the latest saved attempt."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class ScanBrief(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_missing_latest_attempt_does_not_borrow_old_memo_or_age(self):
        self.check(r"""
          const old="FF-2026-12-29-090000",id="FF-2026-12-30-090000";
          state.meta={latestRunId:id,generatedAt:"2026-12-30T09:04:00Z"};
          state.scanHistory=[{runId:old,status:"completed",newWire:90}];
          state.summaries=[{runId:old,status:"completed",headlinesCount:90,finishedAt:"2026-12-29T09:01:00Z"}];
          assert.match(describeLastScan(),/Latest recorded scan details unavailable/);
          assert.doesNotMatch(describeLastScan(),/90|nothing new/);
          assert.equal(staleNotice(Date.parse("2026-12-30T09:05:00Z")),"");
          assert.equal(buildLatestScanBrief(),null);
        """)

    def test_brief_reports_exact_saved_output_and_coverage(self):
        self.check(r"""
          const id="FF-2026-12-30-090000",old="FF-2026-12-29-090000";
          state.meta={latestRunId:id,generatedAt:"2026-12-30T09:04:00Z"};
          state.scanHistory=[{runId:id,status:"completed",trigger:"schedule",startedAt:"2026-12-30T09:00:00Z",finishedAt:"2026-12-30T09:01:00Z",newWire:53,newRadar:2,updatedRadar:1,watch:0,retainedWire:48,retainedRadar:2,coverage:{total:69,read:28,unchanged:2,not_due:38,paused:1}}];
          state.findings=[{runId:id,firstRunId:id,headline:"<New>",sourceUrl:"https://x.test/new",priority:"High",sourceName:"Publisher"},
            {runId:id,firstRunId:old,headline:"Updated",sourceUrl:"https://x.test/update",priority:"Medium"},
            {runId:old,headline:"Earlier unrelated",sourceUrl:"https://x.test/old"}];
          const b=buildLatestScanBrief();
          assert.equal(b.id,id);assert.equal(b.rows.length,2);
          assert.match(b.text,/53 new Wire headlines/);assert.match(b.text,/48 retained Wire/);
          assert.match(b.text,/38 not due/);assert.match(b.text,/1 failure cooldown/);
          assert.match(b.text,/First scored in this scan/);assert.match(b.text,/Older finding rescored/);
          assert.doesNotMatch(b.text,/Earlier unrelated|<New>/);
          assert.match(b.text,/https:\/\/x.test\/new/);
          assert.match(b.text,/not verified compatibility/);
          assert.match(latestScanBriefMarkup(b),/href="https:\/\/x.test\/new"/);
        """)

    def test_bounded_brief_unknowns_and_unsafe_links(self):
        self.check(r"""
          const id="FF-2026-12-30-090000";
          state.meta={latestRunId:id,generatedAt:"2026-12-30T09:04:00Z"};
          state.scanHistory=[{runId:id,status:"interrupted",newWire:null,newRadar:null,updatedRadar:null,watch:null,retainedWire:null,retainedRadar:null,coverage:null}];
          state.findings=Array.from({length:7},(_,i)=>({runId:id,headline:"Lead "+i,sourceUrl:i===0?"javascript:alert(1)":"https://x.test/"+i}));
          const b=buildLatestScanBrief();
          assert.equal(b.rows.length,5);assert.match(b.text,/5 of 7 retained Radar/);
          assert.match(b.text,/Interrupted/);assert.match(b.text,/Finish time not recorded/);
          assert.match(b.text,/Coverage unavailable/);assert.match(b.text,/count not recorded/);
          assert.match(b.text,/First scoring scan unknown/);
          assert.doesNotMatch(b.text,/javascript:|Lead 5/);
          assert.doesNotMatch(latestScanBriefMarkup(b),/javascript:/);
        """)

    def test_copy_invalidation_and_no_automatic_archive_fetch(self):
        self.check(r"""
          const nodes=new Map(); let reject,focused=0;
          document.getElementById=id=>{if(!nodes.has(id))nodes.set(id,{hidden:true,textContent:"",value:"",innerHTML:"",focus(){focused++},select(){}});return nodes.get(id)};
          Object.defineProperty(global,"navigator",{value:{clipboard:{writeText:()=>new Promise((_,bad)=>{reject=bad;})}},configurable:true});
          const id="FF-2026-12-30-090000";
          state.meta={latestRunId:id,generatedAt:"2026-12-30T09:04:00Z"};
          state.scanHistory=[{runId:id,status:"completed",newWire:2}];state.page="home";
          const pending=copyLatestScanBrief();
          state.meta.latestRunId="FF-2026-12-30-120000";
          updateLatestScanBriefContext();
          reject(Error("denied"));
          pending.then(()=>{assert(byId("scanBriefText").hidden);assert.equal(byId("scanBriefText").value,"");assert.equal(focused,0);}).catch(e=>{console.error(e);process.exitCode=1;});
        """)

    def test_header_reports_missing_coverage_explicitly(self):
        self.check(r"""
          const id="FF-2026-12-30-090000";
          state.meta={latestRunId:id};state.scanHistory=[{runId:id,status:"completed",newWire:1,newRadar:0,updatedRadar:0,watch:0,coverage:null}];
          assert.match(describeLastScan(),/Coverage not recorded/);
        """)

    def test_missing_metadata_uses_newest_valid_saved_history_not_old_memo(self):
        self.check(r"""
          const old="FF-2026-12-29-090000",newer="FF-2026-12-30-090000",same="FF-2026-12-30-090000-2";
          state.meta={generatedAt:"2026-12-30T09:04:00Z"};
          state.summaries=[{runId:old,runDate:"2026-12-29",status:"completed",headlinesCount:90}];
          state.scanHistory=[{runId:old,status:"completed",newWire:90},{runId:same,status:"completed",newWire:0,newRadar:0,updatedRadar:0,watch:0},{runId:newer,status:"completed",newWire:53}];
          assert.equal(latestSavedAttempt().runId,same);
          assert.equal(buildLatestScanBrief().id,same);
          assert.doesNotMatch(describeLastScan(),/2026-12-29|90 new headlines/);
        """)
