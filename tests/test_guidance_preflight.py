"""Exact task evidence drives conditional checks; saved history remains intact."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class GuidancePreflight(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_legacy_templates_are_guarded_without_mutating_records(self):
        self.check("""
          const examples=[
            ["Make images or video for a project at home.","image or video"],
            ["Work with voice or audio from home.","voice or audio"],
            ["Hand a routine task to an automation or agent.","automation or agent"],
            ["Build a small tool or script around it.","coding"],
            ["Speed up research, writing, or document work.","research"],
            ["Worth trying hands-on at home.","verify"]
          ];
          for(const [saved,term] of examples){
            const item={headline:"A roundup",atHomeUse:saved,summary:"Publisher text",score:4.5};
            const before=JSON.stringify(item);
            const text=practicalGuidance(item).toLowerCase();
            assert.ok(text.includes(term),text); assert.match(text,/verify/);
            assert.notEqual(practicalGuidance(item),saved);
            assert.equal(JSON.stringify(item),before);
          }
          assert.equal(practicalGuidance({atHomeUse:"Custom recorded guidance"}),"Custom recorded guidance");
        """)

    def test_exact_task_checks_are_not_inferred_from_generic_themes(self):
        self.check("""
          const generic={headline:"Video news recap",atHomeUse:"Make images or video for a project at home."};
          assert.deepEqual(practicalPreflight(generic),[]);
          const speech={headline:"Speech synthesis and transcription release",summary:"Coding agent mentioned in passing",atHomeUse:"Work with voice or audio from home."};
          const checks=practicalPreflight(speech);
          assert.equal(checks.length,2);
          assert.match(checks[0],/language.*voice/i);
          assert.match(checks[1],/audio.*language/i);
          assert.match(practicalPreflightMarkup(speech),/Verify before trying/);
          assert.doesNotMatch(practicalPreflightMarkup(generic),/Verify before trying/);
          assert.match(practicalPreflight({...speech,headline:"PDF conversion",summary:""})[0],/PDF|document/i);
          assert.deepEqual(practicalPreflight({...speech,headline:"A roundup",summary:""}),[]);
        """)

    def test_known_context_and_unavailable_access_do_not_get_setup_advice(self):
        self.check("""
          const base={headline:"Speech synthesis tool",atHomeUse:"Work with voice or audio from home."};
          for(const item of [
            {...base,headline:"Ask HN: Speech synthesis?",sourceName:"Hacker News: AI"},
            {...base,sourceName:"OpenAI News",sourceUrl:"https://openai.com/business/customer-stories/example"},
            {...base,notes:"Flags: corporate_news."},
            {...base,notes:"Flags: availability_unverified."}
          ]) {
            assert.deepEqual(practicalPreflight(item),[]);
            assert.match(practicalGuidance(item),/context|discussion|customer example|availability/i);
          }
          assert.match(practicalGuidance({...base,notes:"Flags: local_inference_unverified."}),/provider/);
          const hn={...base,notes:"Flags: availability_unverified\\nHN discussion ID: 123"};
          assert.deepEqual(practicalPreflight(hn),[]);
          assert.match(practicalGuidance(hn),/availability/);
        """)

    def test_comparison_details_and_copy_share_checks_and_preserve_original(self):
        self.check("""
          const [item]=normalizeFindings([{finding_id:"F-1",headline:"Voice cloning release",
            source_url:"https://example.com/voice",date:"2026-12-30",summary:"Official release",
            at_home_use:"Work with voice or audio from home.",priority:"High",score:4.5,source_name:"Example"}]);
          const original=JSON.stringify(item);
          assert.match(cardHtml(item),/topic lead/i);
          assert.match(compareCard(item),/Verify before trying/);
          assert.match(compareCard(item),/language.*voice/i);
          const copy=buildRadarShortlist([item]).text;
          assert.match(copy,/Verify before trying/);
          assert.match(copy,/language.*voice/i);
          let html="";
          document.getElementById=()=>({set innerHTML(v){html=v},showModal(){}});
          showFinding(item);
          assert.match(html,/Verify before trying/);
          assert.equal(JSON.stringify(item),original);
        """)

    def test_catalog_gate_check_is_scoped_and_prioritized(self):
        self.check("""
          const hub={sourceName:"Hugging Face: Trending MLX",sourceUrl:"https://huggingface.co/org/model",
            headline:"Model listing",summary:"Trending MLX catalog model on Hugging Face, license mit.",
            notes:"30 likes on Hugging Face; task tag: text-to-speech; gated access (manual approval)."};
          assert.match(practicalPreflight(hub)[0],/required approval/);
          assert.match(practicalPreflight(hub)[1],/voice permissions/);
          assert.deepEqual(practicalPreflight({...hub,sourceUrl:"https://unrelated.example/org/model"}),[]);
          assert.deepEqual(practicalPreflight({...hub,sourceName:"Other publisher"}),[]);
          assert.equal(practicalPreflight({...hub,notes:"30 likes on Hugging Face; task tag: text-to-speech; access gate: explicitly not gated."}).length,1);
        """)
