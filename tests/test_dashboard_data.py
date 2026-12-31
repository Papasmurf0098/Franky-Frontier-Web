"""Offline regressions for the snapshot contract and stale-response recovery."""

import shutil
import unittest
from . import test_dashboard_logic as dashboard
from franky import DATA_SCHEMA_VERSION


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class DashboardData(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_incomplete_or_incompatible_snapshot_is_not_a_successful_empty_scan(self):
        self.check("""
            const valid = {schema_version:2, generated_at:"2026-11-03T12:15:00Z",
              repository:"owner/repo", headlines:[],findings:[],summaries:[],
              watchlist:[], foundationalTools:[],sources:[]};
            global.fetch = async () => ({ok:true,json:async()=>valid});
            (async ()=>{
              const empty = await loadFrankyData();
              assert.deepEqual(empty.findings,[]);
              assert.equal(empty.meta.schemaVersion,2);
              const current={...valid,schema_version:3,headlines:[{url:"https://example.test/a",headline:"Story",captured_at:"2026-11-03T09:00:00Z",later_observed_at:"2026-11-03T10:00:00Z"}]};
              global.fetch=async()=>({ok:true,json:async()=>current});
              const newest=await loadFrankyData();
              assert.equal(newest.meta.schemaVersion,3);
              assert.equal(newest.headlines[0].laterObservedAt,"2026-11-03T10:00:00Z");
              for (const bad of [{...valid, findings:undefined}, {...valid, schema_version:4}, {...valid, schema_version:3, headlines:[{}]},
                  {...valid, generated_at:"bad"}, {...valid, sources:[null]},
                  {...valid, headlines:{}}, {}]) {
                global.fetch=async()=>({ok:true,json:async()=>bad});
                await assert.rejects(loadFrankyData, /snapshot|format/i);
              }
            })().catch(err=>{console.error(err);process.exitCode=1;});
        """)

    def test_dashboard_schema_matches_python_publisher(self):
        self.check("assert.equal(DATA_SCHEMA_VERSION, %d)" % DATA_SCHEMA_VERSION)

    def test_same_generation_and_older_responses_are_distinguished(self):
        self.check("""
            const current="2026-11-03T12:15:00Z";
            assert.equal(snapshotRelation("2026-11-03T12:14:59Z",current),"older");
            assert.equal(snapshotRelation("2026-11-03T07:15:00-05:00",current),"same");
            assert.equal(snapshotRelation("2026-11-03T12:15:01Z",current),"newer");
            assert.equal(snapshotRelation(current,""),"newer");
        """)

    def test_calendar_refresh_detects_midnight_but_not_a_repeated_dst_hour(self):
        self.check("""
            assert.ok(!radarDayChanged(Date.parse("2026-11-01T01:30:00-04:00"),
                                      Date.parse("2026-11-01T01:30:00-05:00")));
            assert.ok(radarDayChanged(Date.parse("2026-11-01T23:59:59-05:00"),
                              Date.parse("2026-11-02T00:00:00-05:00")));
        """)
