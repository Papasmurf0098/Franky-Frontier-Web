"""Invalid calendar values must not appear as source events or falsely group as today."""
import os
import shutil
import subprocess
import unittest
from .test_dashboard_logic import SCRIPT


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class StrictDisplayDates(unittest.TestCase):
    def check(self, assertions):
        code='const assert=require("assert").strict;const document={getElementById:()=>null};\n'
        code+=SCRIPT.replace("    init();","")+"\n"+assertions
        for zone in ("America/New_York","UTC"):
            with self.subTest(zone=zone):
                run=subprocess.run(["node","-"],input=code,text=True,capture_output=True,timeout=10,env=dict(os.environ,TZ=zone))
                self.assertEqual(run.returncode,0,run.stderr)

    def test_invalid_day_and_timestamp_are_never_normalized_into_events(self):
        self.check("""
          for(const invalid of ["2026-02-30","2026-13-01","2026-00-04","2026-11-3","2026-11-01junk","2026-11-01T00:00:00Z"]) assert.equal(parseDay(invalid),null);
          assert.ok(parseDay("2024-02-29"));assert.equal(parseDay("0001-01-01").getFullYear(),1);
          for(const invalid of ["2026-02-30T01:00:00Z","2026-12-01T00:00:00","2026-12-01T24:00:00Z","2026-12-01T00:60:00Z"]) assert.equal(parseMoment(invalid),null);
          assert.equal(+parseMoment("2026-11-01T01:30:00-04:00"),Date.parse("2026-11-01T05:30:00Z"));
          assert.equal(+parseMoment("2026-11-01T01:30:00-05:00"),Date.parse("2026-11-01T06:30:00Z"));
          assert.ok(parseMoment("2026-12-30T13:00:00.123456+00:00"));
          const original="2026-11-01T01:30:00-04:00";
          parseMoment(original).setTime(0);
          assert.equal(+parseMoment(original),Date.parse("2026-11-01T05:30:00Z"));
          assert.equal(parseMoment("2026-02-30T01:00:00Z"),null);
          assert.ok(momentCache.size<=MOMENT_CACHE_LIMIT);
        """)

    def test_local_calendar_clock_is_shared_and_future_is_not_today(self):
        self.check("""
          state.asOf=Date.parse("2026-11-08T12:00:00Z");
          assert.equal(daysAgo("2026-11-08"),0);
          assert.equal(daysAgo("2026-11-01"),7);
          assert.equal(daysAgo("2026-11-09"),-1);
          assert.equal(relativeDay("2026-11-09"),"Date ahead");
          assert.equal(relativeDay("2026-11-08"),"Today");
          assert.equal(relativeDay("2026-02-30"),"");
          assert.equal(watchReviewAge({lastReviewed:"2026-11-01"}),7);
          assert.equal(watchReviewAge({lastReviewed:"2026-11-09"}),null);
          assert.ok(!findingInPeriod({date:"2026-11-01"},7));
          assert.ok(findingInPeriod({date:"2026-11-01"},8));
          state.sort="newest";
          const groups=groupFindings([{date:"2026-11-09"},{date:"2026-11-08"},{date:"2026-02-30"}]);
          assert.deepEqual([...groups.keys()],["Date ahead","Today","Date unknown"]);
        """)

    def test_invalid_source_time_falls_back_to_capture_without_counting_hourly(self):
        self.check("""
          const rows=normalizeHeadlines([
            {url:"https://x.test/a",headline:"A",date:"2026-02-30",published_at:"2026-02-30T12:00:00Z",captured_at:"2026-03-03T12:00:00Z"},
            {url:"https://x.test/b",headline:"B",date:"2026-03-03",published_at:"2026-03-03T12:00:00",captured_at:"2026-03-03T12:01:00Z"}
          ]);
          const a=rows.find(x=>x.url.endsWith("/a")),b=rows.find(x=>x.url.endsWith("/b"));
          assert.equal(a.precise,0);assert.equal(a.when,Date.parse(a.capturedAt));
          assert.match(agoLabel(a),/^Seen /);assert.match(fixedLabel(a),/^Seen /);
          assert.equal(b.precise,0);
          assert.doesNotMatch(whenTag(a),/2026-02-30/);
          assert.doesNotMatch(watchCard({item:"A",dateAdded:"2026-02-30"}),/Added|2026-02-30/);
        """)
