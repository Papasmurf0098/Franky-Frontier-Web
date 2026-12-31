"""Phone controller, remote host and inference location are distinct evidence."""
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard


class BionicConfig(unittest.TestCase):
    def test_distinct_desktop_phone_and_headless_labels(self):
        rows={x["tool_id"]:x for x in load_tools(Path(__file__).resolve().parents[1]/"config/foundational_tools.json")}
        desktop=rows["bionic-desktop"];phone=rows["bionic-ios"];daemon=rows["llmster"]
        self.assertIn("Laptop",desktop["accessibility"])
        self.assertIn("Runs locally",desktop["accessibility"])
        self.assertIn("Remote agent host",desktop["accessibility"])
        self.assertIn("Remote agent control",desktop["accessibility"])
        self.assertIn("Phone",phone["accessibility"])
        self.assertIn("Remote agent control",phone["accessibility"])
        self.assertNotIn("Runs locally",phone["accessibility"])
        self.assertIn("Remote agent host",daemon["accessibility"])
        for text in ["not arbitrary native","Apple Foundation","linked host","Sign in","permissions","cloud"]:
            self.assertIn(text,phone["why_foundational"])
        for text in ["separate app","credits","manual review","external files","LM Link"]:
            self.assertIn(text,desktop["why_foundational"])


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class BionicUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check
    def test_remote_roles_and_exact_access_filters(self):
        self.check("""
          const host={id:"bionic-desktop",name:"Bionic Desktop",access:"Laptop | No-code | Runs locally | Remote agent host | Remote agent control"},
            phone={id:"bionic-ios",name:"Bionic for iOS",access:"Phone | No-code | Remote agent control"},
            daemon={id:"llmster",name:"llmster",access:"Laptop | Code | Runs locally | Remote agent host"},
            gui={id:"lm-studio",name:"LM Studio",access:"Laptop | No-code | Runs locally"};
          state.tools=[phone,daemon,gui,host];
          const filter="workflow:remote-agents";
          assert.deepEqual(selectToolRows(state.tools,filter).map(x=>x.id),["bionic-desktop","llmster","bionic-ios"]);
          assert.deepEqual(selectToolRows(state.tools,filter,"device:phone").map(x=>x.id),["bionic-ios"]);
          assert.deepEqual(selectToolRows(state.tools,filter,"execution:remote-host").map(x=>x.id),["bionic-desktop","llmster"]);
          assert.deepEqual(selectToolRows(state.tools,filter,"execution:remote-control").map(x=>x.id),["bionic-desktop","bionic-ios"]);
          assert.ok(!localCapableTool(phone));
          assert.deepEqual(selectToolRows(state.tools,"workflow:agents").map(x=>x.id),["bionic-desktop"]);
          assert.match(workflowRole(phone,filter),/linked host/);
          assert.match(toolWorkflowNote(filter),/not.*phone/i);
          const values={filter,access:"execution:remote-control"};
          assert.deepEqual(parseViewHash(makeSharedFragment("tools",values)).shared,values);
        """)

    def test_exact_reciprocal_remote_connections_and_checklist_context(self):
        self.check("""
          const host={id:"bionic-desktop",name:"Bionic Desktop"},phone={id:"bionic-ios",name:"Bionic for iOS"},
            daemon={id:"llmster",name:"llmster"},gui={id:"lm-studio",name:"LM Studio"};
          state.tools=[host,phone,daemon,gui];
          assert.deepEqual(toolConnectionRows(phone).map(x=>x.target.id),["bionic-desktop","llmster"]);
          assert.ok(toolConnectionRows(phone).every(x=>x.kind==="remote-agent"));
          assert.match(toolConnectionMarkup(phone),/remote agent control/i);
          assert.doesNotMatch(toolConnectionMarkup(phone),/Documented local connections/);
          assert.ok(toolConnectionRows(host).some(x=>x.target.id==="lm-studio"&&x.kind!=="remote-agent"));
          assert.match(toolCompareFields(phone).find(x=>x[0]==="Documented setup connections")[1],/remote agent control/);
          state.toolFilter="workflow:remote-agents";
          const copy=buildWorkflowChecklist();assert.equal(copy.count,3);
          assert.match(copy.text,/Bionic for iOS → Bionic Desktop.*remote agent control/);
          assert.match(copy.text,/Bionic for iOS → llmster.*remote agent control/);
          state.tools.push({...daemon});
          assert.deepEqual(toolConnectionRows(phone).map(x=>x.target.id),["bionic-desktop"]);
        """)

    def test_shared_publisher_announcement_not_exact_product_release_or_broad_term(self):
        self.check("""
          const phone={id:"bionic-ios",name:"Bionic for iOS"},host={id:"bionic-desktop",name:"Bionic Desktop"},gui={id:"lm-studio",name:"LM Studio"};
          state.tools=[phone,host,gui];state.sources=[{name:"LM Studio Announcements",retained_wire_count:3}];
          state.headlines=[{sourceName:"LM Studio Announcements",headline:"Introducing Bionic for iOS"}];
          assert.deepEqual(announcementGuidesForSource("LM Studio Announcements").map(x=>x.id),["lm-studio","bionic-desktop","bionic-ios"]);
          assert.equal(toolAnnouncementPreview(phone).retained,3);
          assert.equal(configuredToolReleaseSource(phone),"");
          assert.equal(configuredToolReleaseSource(host),"");
          assert.equal(TOOL_NEWS_TERMS.get(phone.id),"Bionic for iOS");
          assert.equal(TOOL_NEWS_TERMS.get(host.id),"LM Studio Bionic");
          assert.equal(wireEventType(state.headlines[0]),"other");
        """)
