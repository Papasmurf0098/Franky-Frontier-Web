"""Exercise the local-lead presentation without mutating published data."""

import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class PracticalGuidance(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_legacy_local_guidance_is_corrected_without_rewriting_source_summary_or_other_guidance(self):
        self.check("""
            const old = "Try running it locally on your laptop.";
            const phone = {access:"Phone | Code | Runs locally", atHomeUse:old, summary:"Publisher wording"};
            const both = {access:"Both | Low-code | Runs locally", atHomeUse:old};
            const laptop = {access:"Laptop | Code | Runs locally", atHomeUse:old};
            assert.match(practicalGuidance(phone), /phone/);
            assert.match(practicalGuidance(phone), /provider/);
            assert.doesNotMatch(practicalGuidance(phone), /laptop/);
            assert.match(practicalGuidance(both), /phone or laptop/);
            assert.match(practicalGuidance(laptop), /requirements/);
            assert.equal(phone.summary,"Publisher wording");
            assert.equal(phone.atHomeUse,old);
            assert.equal(practicalGuidance({access:"Phone | Code", atHomeUse:"Other guidance"}),"Other guidance");
            assert.match(chips(phone), /Local-use lead/);
            assert.ok(!chips(phone).includes(">Runs locally<"));
            state.filters.view="local";
            assert.ok(matchesFilters(phone,""));
            assert.match(friendlyNotes("Flags: local_inference_unverified, availability_unverified"),
                         /Local AI processing unverified.*Availability unverified/);
        """)

    def test_historical_ask_hn_guidance_is_explicit_without_rewriting_priority(self):
        self.check("""
            const item = {headline:"Ask HN: What tools do you use?",sourceName:"Hacker News: AI",
                          atHomeUse:"Worth trying hands-on at home.",priority:"High"};
            assert.match(practicalGuidance(item),/discussion/);
            assert.match(chips(item),/Discussion lead/);
            assert.equal(item.priority,"High");
            assert.doesNotMatch(chips({...item,sourceName:"Other publisher"}),/Discussion lead/);
            assert.match(friendlyNotes("Flags: discussion_only"),/Discussion lead/);
        """)

    def test_radar_calendar_period_combines_with_other_filters_and_preserves_all_dates(self):
        self.check("""
            state.asOf = Date.parse("2026-11-07T12:00:00Z");
            const rows = [
              {id:"first",date:"2026-11-01",access:"Both | No-code",category:"Tools"},
              {id:"today",date:"2026-11-07",access:"Laptop | Code",category:"Tools"},
              {id:"old",date:"2026-10-31",access:"Laptop | No-code",category:"Tools"},
              {id:"future",date:"2026-11-08",access:"Both | No-code",category:"Tools"},
              {id:"unknown",date:"",access:"Both | No-code",category:"Tools"},
              {id:"other",date:"2026-11-06",access:"Both | No-code",category:"Other"},
            ];
            state.filters.period="7";
            assert.deepEqual(rows.filter(r=>matchesFilters(r,"")).map(r=>r.id),["first","today","other"]);
            assert.ok(isFilteringRadar());
            state.filters.access="Laptop";
            state.filters.barrier="No-code";
            state.filters.category="Tools";
            assert.deepEqual(rows.filter(r=>matchesFilters(r,"")).map(r=>r.id),["first"]);
            state.filters.period="";
            state.filters.access=state.filters.barrier=state.filters.category="";
            assert.equal(rows.filter(r=>matchesFilters(r,"")).length,rows.length);
            assert.ok(!isFilteringRadar());
            assert.ok(!findingInPeriod({date:"2026-02-31"},7));
        """)

    def test_publisher_customer_story_context_preserves_captured_score_and_source(self):
        self.check("""
          const raw={sourceName:"OpenAI News",sourceUrl:"https://openai.com/business/customer-stories/example-team",
            headline:"A company built an agent",summary:"Publisher wording",priority:"High",score:4.5,
            atHomeUse:"Worth trying hands-on at home.",access:"Laptop | Code"};
          const before=JSON.stringify(raw);
          assert.equal(isPublisherCaseStudy(raw),true);
          assert.equal(isPublisherCaseStudy({...raw,sourceUrl:"HTTPS://OPENAI.COM/business/customer-stories/example-team"}),true);
          assert.match(metaLine(raw),/Publisher customer story/);
          assert.match(practicalGuidance(raw),/customer example/);
          assert.match(practicalGuidance(raw),/check separately/i);
          assert.match(chips(raw),/High/);
          assert.equal(JSON.stringify(raw),before);
          assert.match(friendlyNotes("Flags: publisher_case_study",raw),/Publisher customer story/);
          for(const url of ["https://other.test/business/customer-stories/example-team",
                            "https://openai.com.evil.test/business/customer-stories/example-team",
                            "https://openai.com/business/customer-stories/",
                            "https://openai.com/business/learn/tutorial",
                            "https://openai.com/business/customer-stories/example-team/more",
                            "https://user:pass@openai.com/business/customer-stories/example-team",
                            "https://openai.com/index/../business/customer-stories/example-team"]) {
            const other={...raw,sourceUrl:url};
            assert.equal(isPublisherCaseStudy(other),false,url);
            assert.doesNotMatch(metaLine(other),/Publisher customer story/);
            assert.match(practicalGuidance(other),/Possible hands-on lead/);
            assert.doesNotMatch(practicalGuidance(other),/customer example/);
          }
          assert.equal(isPublisherCaseStudy({...raw,sourceName:"Another publisher"}),false);
        """)
