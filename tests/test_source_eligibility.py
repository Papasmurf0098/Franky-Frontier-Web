"""Published source eligibility is derived from saved state, not scan activity."""
import json
import shutil
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from franky.scanner import source_due, circuit_open
from franky.site import build_site
from franky.timeutil import iso
from .helpers import FIXED_NOW, temp_store
from . import test_dashboard_logic as dashboard


class SourceEligibilityPublication(unittest.TestCase):
    def test_cadence_retry_and_pause_match_scheduler_boundaries(self):
        from franky.eligibility import eligibility
        now=FIXED_NOW
        checked=now-timedelta(hours=2)
        source={"url":"https://a.test/feed","cadence_hours":5}
        for status in ("ok","not_modified","error","empty","robots_blocked","offline","circuit_open"):
            for pause in ("",iso(now+timedelta(hours=6)),iso(now-timedelta(hours=1))):
                row={"last_checked":iso(checked),"status":status,"circuit_open_until":pause}
                value=eligibility(source,row)
                for clock in (now,now+timedelta(hours=3),now+timedelta(hours=6)):
                    due=source_due(source,row,clock)[0] and not circuit_open(row,clock)
                    self.assertEqual(value["eligible_at"] <= iso(clock),due,(status,pause,clock))
                self.assertEqual(value["cadence_hours"],5)
        self.assertEqual(eligibility(source,{})["reason"],"first_check")
        self.assertEqual(eligibility(source,{"last_checked":"bad"})["reason"],"unknown")

    def test_host_wait_from_retired_source_is_included_without_private_fields(self):
        from franky.eligibility import eligibility, authority_waits
        until=iso(FIXED_NOW+timedelta(hours=3))
        history=[{"url":"https://a.test/retired","retry_not_before":until},
                 {"url":"https://a.test/short","retry_not_before":iso(FIXED_NOW+timedelta(hours=1))},
                 {"url":"https://b.test/feed","retry_not_before":iso(FIXED_NOW+timedelta(hours=8))},
                 {"url":"https://[broken","retry_not_before":until}]
        waits=authority_waits(history)
        source={"url":"https://a.test/current","cadence_hours":2}
        value=eligibility(source,{},waits)
        self.assertEqual(value["eligible_at"],until)
        self.assertEqual(value["server_wait_until"],until)
        self.assertEqual(value["reason"],"server_wait")
        self.assertEqual(eligibility({"url":"https://a.test:444/feed"}, {}, waits)["reason"],"first_check")

    def test_snapshot_keeps_active_config_and_marks_unchecked_sources(self):
        store=temp_store(self)
        past=iso(FIXED_NOW-timedelta(hours=2))
        with store.transaction() as conn:
            conn.execute("INSERT INTO source_state(url,name,status,last_checked,last_success,etag,last_modified) VALUES('https://a.test/feed','Old A','ok',?,?,'private','private')",(past,past))
            conn.execute("INSERT INTO source_state(url,name,status,last_checked) VALUES('https://retired.test/feed','Retired','error',?)",(past,))
            if "retry_not_before" not in [row["name"] for row in conn.execute("PRAGMA table_info(source_state)")]:
                conn.execute("ALTER TABLE source_state ADD COLUMN retry_not_before TEXT")
            conn.execute("UPDATE source_state SET retry_not_before=? WHERE url='https://a.test/feed'",(iso(FIXED_NOW+timedelta(hours=1)),))
        config=[{"url":"https://a.test/feed","name":"A","cadence_hours":5},
                {"url":"https://b.test/feed","name":"B","cadence_hours":2},
                {"url":"https://c.test/feed","name":"C","enabled":False}]
        with TemporaryDirectory() as tmp:
            out=build_site(store,Path(__file__).resolve().parents[1]/"site",Path(tmp)/"dist",sources=config,now=FIXED_NOW)
            rows=json.loads((out/"data.json").read_text())["sources"]
        self.assertEqual([r["name"] for r in rows],["A","B"])
        self.assertEqual(rows[0]["eligibility"]["eligible_at"],iso(FIXED_NOW+timedelta(hours=3)))
        self.assertEqual(rows[1]["eligibility"]["reason"],"first_check")
        for row in rows:
            self.assertFalse({"etag","last_modified","retry_not_before"} & row.keys())
        self.assertNotIn("eligibility",store.source_state("https://a.test/feed"))


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class SourceEligibilityUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_separate_eligibility_and_health_with_exact_boundary(self):
        self.check("""
          const now=Date.parse("2026-11-03T12:00:00Z"), later="2026-11-03T15:00:00Z";
          const row=(name,status,date,reason,block="",server="")=>({name,status,eligibility:{cadence_hours:5,eligible_at:date,reason,pause_until:block,server_wait_until:server}});
          const rows=[row("Alpha","ok",later,"cadence"),row("Alpha Error","error","","first_check"),
             row("Paused","circuit_open",later,"cooldown",later),
             row("Wait","ok",later,"server_wait","",later),{name:"Legacy",status:"ok"}];
          assert.deepEqual(sourceEligibilityCounts(rows,now),{eligible:1,waiting:1,paused:2,unknown:1});
          assert.deepEqual(sourceEligibilityCounts(rows,Date.parse(later)),{eligible:4,waiting:0,paused:0,unknown:1});
          assert.deepEqual(selectSourceHealth(rows,"Alpha",false,false,"waiting",now).map(r=>r.name),["Alpha"]);
          assert.deepEqual(selectSourceHealth(rows,"Alpha",true,false,"eligible",now).map(r=>r.name),["Alpha Error"]);
          assert.equal(sourceEligibility({...rows[0],eligibility:{...rows[0].eligibility,eligible_at:"bad"}},now).kind,"unknown");
          assert.equal(sourceEligibility({...rows[0],eligibility:{...rows[0].eligibility,eligible_at:"2026-11-03T15:00:00"}},now).kind,"unknown");
          assert.match(sourceEligibilityMarkup(rows[3],now),/server/i);
          assert.match(sourceEligibilityMarkup(rows[2],Date.parse(later)),/Eligible/);
          assert.match(sourceEligibilityMarkup(rows[4],now),/unavailable/i);
          assert.deepEqual(sourceHealthCounts(rows),{read:3,unchanged:0,attention:2});
        """)

    def test_eligibility_sort_and_multiple_boundaries_explain_the_actual_wait(self):
        self.check("""
          const at=Date.parse("2026-11-03T12:00:00Z"), later="2026-11-03T18:00:00Z";
          const pause="2026-11-03T13:00:00Z", server="2026-11-03T14:00:00Z";
          const source={name:"Later",status:"error",eligibility:{cadence_hours:24,eligible_at:later,
             reason:"cadence",pause_until:pause,server_wait_until:server}};
          const first={name:"First",status:"",eligibility:{cadence_hours:5,eligible_at:"",
             reason:"first_check",pause_until:"",server_wait_until:""}};
          const old={name:"Old",status:"ok"};
          const early={name:"Early",status:"ok",eligibility:{cadence_hours:2,eligible_at:pause,
             reason:"cadence",pause_until:"",server_wait_until:""}};
          assert.deepEqual(selectSourceHealth([old,source,early,first],"",false,false,"",at,"next").map(r=>r.name),
            ["First","Early","Later","Old"]);
          const markup=sourceEligibilityMarkup(source,at);
          assert.match(markup,/Server wait until/);assert.match(markup,/Failure cooldown until/);
          assert.match(markup,/2026-11-03T13:00:00.000Z/);assert.match(markup,/2026-11-03T14:00:00.000Z/);
          assert.match(markup,/2026-11-03T18:00:00.000Z/);
          assert.equal(sourceEligibility(source,Date.parse(server)).kind,"waiting");
          assert.doesNotMatch(sourceEligibilityMarkup(source,Date.parse(server)),/Server wait until|Failure cooldown until/);
        """)

    def test_legacy_v2_does_not_accept_v3_eligibility_metadata(self):
        self.check("""
            const source={name:"A",status:"ok",eligibility:{cadence_hours:24,eligible_at:"",reason:"first_check",pause_until:"",server_wait_until:""}};
            const valid={schema_version:2,generated_at:"2026-11-03T12:00:00Z",repository:"owner/repo",headlines:[],findings:[],summaries:[],
                         watchlist:[],foundationalTools:[],sources:[source]};
            global.fetch=async()=>({ok:true,json:async()=>valid});
            (async()=>{
              const old=await loadFrankyData();
              assert.equal(sourceEligibility(old.sources[0],Date.now()).kind,"unknown");
              global.fetch=async()=>({ok:true,json:async()=>({...valid,schema_version:3})});
              const next=await loadFrankyData();
              assert.equal(sourceEligibility(next.sources[0],Date.now()).kind,"eligible");
            })().catch(err=>{console.error(err);process.exitCode=1;});
        """)

    def test_explicit_utc_distinguishes_repeated_local_hour_and_rejects_impossible_dates(self):
        self.check("""
          const before="2026-11-01T05:30:17Z",after="2026-11-01T06:30:17Z";
          assert.equal(eligibilityMoment(after)-eligibilityMoment(before),3600000);
          assert.equal(eligibilityMoment("2026-11-31T05:30:00Z"),null);
          assert.equal(eligibilityMoment("2026-11-01T01:30:00"),null);
          const markup=sourceEligibilityTime(eligibilityMoment(after));
          assert.match(markup,/1:30:17/);
          assert.match(markup,/EST/);
          assert.match(sourceEligibilityTime(eligibilityMoment(before)),/EDT/);
        """)

    def test_invalid_timing_distinguished_from_legacy_unknown_without_guessing(self):
        self.check("""
          const now=Date.parse("2026-11-03T12:00:00Z");
          const first={status:"ok",name:"Blocked",eligibility:{cadence_hours:2,reason:"unknown",timing_issue:"authority",
            eligible_at:"",pause_until:"",server_wait_until:""}};
          const own={...first,name:"Own",eligibility:{...first.eligibility,timing_issue:"source"}};
          const legacy={name:"Legacy",status:"ok"};
          const good={name:"Good",status:"ok",eligibility:{cadence_hours:2,reason:"first_check",
            eligible_at:"",pause_until:"",server_wait_until:""}};
          assert.match(sourceEligibilityMarkup(first,now),/Invalid saved server timing/);
          assert.match(sourceEligibilityMarkup(own,now),/Invalid saved source timing/);
          assert.doesNotMatch(sourceEligibilityMarkup(legacy,now),/Invalid saved/);
          assert.deepEqual(sourceEligibilityCounts([first,own,legacy,good],now),{eligible:1,waiting:0,paused:0,unknown:3});
          assert.equal(sourceHealthCounts([first,own,legacy,good]).read,4);
        """)


class InvalidEligibilityEvidence(unittest.TestCase):
    def test_same_authority_unknown_dominates_valid_wait_and_own_timing(self):
        from franky.eligibility import authority_waits, eligibility
        now=FIXED_NOW
        rows=[{"url":"https://a.test/retired","retry_not_before":"2026-11-04T12:00:00"},
              {"url":"https://a.test/valid","retry_not_before":iso(now+timedelta(hours=4))},
              {"url":"https://b.test/valid","retry_not_before":iso(now+timedelta(hours=3))},
              {"url":"https://[broken","retry_not_before":"bad"}]
        for seq in (rows,list(reversed(rows))):
            waits=authority_waits(seq)
            a=eligibility({"url":"https://a.test/current"}, {}, waits)
            self.assertEqual(a["reason"],"unknown");self.assertEqual(a["timing_issue"],"authority")
            b=eligibility({"url":"https://b.test/current"}, {}, waits)
            self.assertEqual(b["reason"],"server_wait")
            self.assertEqual(eligibility({"url":"https://a.test:444/feed"}, {}, waits)["reason"],"first_check")
            self.assertEqual(eligibility({"url":"https://c.test/feed"},{"last_checked":"bad"},waits)["timing_issue"],"source")
            self.assertEqual(eligibility({"url":"https://c.test/feed"},{"last_checked":"9999-12-31T23:59:59Z"},waits)["timing_issue"],"source")

    def test_export_uses_invalid_retired_wait_without_exposing_raw_saved_value(self):
        store=temp_store(self)
        with store.transaction() as conn:
            if "retry_not_before" not in [row["name"] for row in conn.execute("PRAGMA table_info(source_state)")]:
                conn.execute("ALTER TABLE source_state ADD COLUMN retry_not_before TEXT")
            conn.execute("INSERT INTO source_state(url,name,status,retry_not_before) VALUES('https://a.test/retired','Retired','error','bad-private-string')")
            conn.execute("INSERT INTO source_state(url,name,status,last_checked) VALUES('https://a.test/current','A','ok',?)",(iso(FIXED_NOW),))
        config=[{"url":"https://a.test/current","name":"A","cadence_hours":2},{"url":"https://b.test/current","name":"B","cadence_hours":2}]
        with TemporaryDirectory() as tmp:
            out=build_site(store,Path(__file__).resolve().parents[1]/"site",Path(tmp)/"dist",sources=config,now=FIXED_NOW)
            value=(out/"data.json").read_text()
            rows=json.loads(value)["sources"]
        self.assertNotIn("bad-private-string",value)
        self.assertEqual(rows[0]["status"],"ok")
        self.assertEqual(rows[0]["eligibility"]["timing_issue"],"authority")
        self.assertEqual(rows[1]["eligibility"]["reason"],"first_check")
