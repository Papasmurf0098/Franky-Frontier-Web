"""Separate on-device chat, dictation and remote execution in the tool shelf."""
import json
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard

class MobileGuideConfig(unittest.TestCase):
    def test_distinct_documented_mobile_guides(self):
        rows={t["tool_id"]:t for t in load_tools(Path(__file__).resolve().parents[1]/"config/foundational_tools.json")}
        self.assertTrue({"locally-ai","google-ai-edge-gallery","google-ai-edge-eloquent"} <= rows.keys())
        self.assertIn("Remote model access",rows["locally-ai"]["accessibility"])
        self.assertNotIn("Remote agent",rows["locally-ai"]["accessibility"])
        self.assertIn("iOS 17",rows["google-ai-edge-gallery"]["why_foundational"])
        self.assertIn("original",rows["google-ai-edge-eloquent"]["why_foundational"].lower())
        self.assertNotIn("Remote model access",rows["google-ai-edge-eloquent"]["accessibility"])

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class MobileGuideUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check
    def test_mobile_workflow_exact_roles_and_share(self):
        self.check(r"""
          const ids=["pocketpal","locally-ai","google-ai-edge-gallery","google-ai-edge-eloquent","draw-things","local-code","bionic-ios"];
          state.tools=[...ids.map(id=>({id,name:id,access:"Both | No-code"})),{id:"other",name:"Phone AI",access:"Phone | No-code"}];
          const filter="workflow:mobile-ai";
          assert.deepEqual(selectToolRows(state.tools,filter,"device:phone").map(x=>x.id),ids);
          assert.match(workflowRole(state.tools[6],filter),/linked host/);
          assert.match(toolWorkflowNote(filter),/remote model inference.*remote agent/i);
          assert.deepEqual(parseViewHash(makeSharedFragment("tools",{filter,access:"device:phone"})).shared,{filter,access:"device:phone"});
          state.tools.push({...state.tools[1]});
          assert.deepEqual(selectToolRows(state.tools,filter).map(x=>x.id),ids.filter(x=>x!=="locally-ai"));
        """)
    def test_remote_model_access_is_not_agent_control_or_local_connection(self):
        self.check(r"""
          const mobile={id:"locally-ai",name:"Locally AI",access:"Both | No-code | Runs locally | Remote model access"},
            studio={id:"lm-studio",name:"LM Studio",access:"Laptop | No-code | Runs locally"},
            phone={id:"bionic-ios",name:"Bionic for iOS",access:"Phone | No-code | Remote agent control"};
          state.tools=[mobile,studio,phone];
          assert.deepEqual(selectToolRows(state.tools,"","execution:remote-model").map(x=>x.id),["locally-ai"]);
          assert.equal(matchesToolAccess(mobile,"execution:remote-control"),false);
          assert.equal(toolConnectionRows(mobile)[0].kind,"remote-model");
          assert.match(toolConnectionMarkup(mobile),/remote model access/i);
          assert.doesNotMatch(toolConnectionMarkup(mobile),/Documented local connections/);
          assert.match(toolCompareFields(mobile).find(x=>x[0]==="Documented setup connections")[1],/remote model access/);
          state.toolFilter="workflow:mobile-ai";
          assert.match(buildWorkflowChecklist().text,/Locally AI → LM Studio.*remote model access/i);
          assert.equal(toolNewsPreview(mobile).query,'"Locally AI"');
          assert.deepEqual(parseViewHash(makeSharedFragment("tools",{access:"execution:remote-model"})).shared,{access:"execution:remote-model"});
          state.sources=[{name:"LM Studio Announcements",retained_wire_count:3}];
          assert.equal(toolAnnouncementPreview(mobile).source,"LM Studio Announcements");
          assert.equal(toolReleasePreview(mobile),null);
        """)
