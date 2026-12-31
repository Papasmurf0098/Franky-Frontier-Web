"""Bionic version source stays separate from iPhone app and desktop builds."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class BionicChangelogUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_native_version_day_and_exact_release_type(self):
        self.check("""
          const [row]=normalizeHeadlines([{source_name:"Bionic Stable Changelog",headline:"Bionic 1.2.9",date:"2026-12-24",published_at:"",
            captured_at:"2026-12-31T05:30:00Z",later_observed_at:"2027-01-01T05:00:00Z",
            signal:"Publisher listing: Bionic 1.2.9 dated 2026-12-23. First recorded version date retained. No exact release time or iOS app build inferred."}]);
          assert.equal(wireEventType(row),"release");
          assert.match(fixedLabel(row),/^First saved version date/);
          assert.match(sourceEventContextLabel(row),/First saved version date/);
          assert.match(captureSignalMarkup(row),/2026-12-23/);
          assert.match(timelineStamp(row).label,/First saved version date/);
          assert.equal(row.precise,0);
          assert.equal(wireEventType({...row,sourceName:"LM Studio Announcements"}),"other");
          assert.equal(sourceEventLabel({...row,sourceName:"Bionic unofficial"}),"");
          assert.equal(sourceEventLabel({...row,sourceName:"LM Studio Stable Changelog"}),"First saved build date");
        """)

    def test_exact_desktop_version_source_and_shared_announcements_remain_separate(self):
        self.check("""
          const studio={id:"lm-studio",name:"LM Studio"},desk={id:"bionic-desktop",name:"Bionic Desktop"},phone={id:"bionic-ios",name:"Bionic for iOS"};
          state.tools=[studio,desk,phone];
          state.sources=[{name:"Bionic Stable Changelog",retained_wire_count:3},{name:"LM Studio Stable Changelog",retained_wire_count:3},{name:"LM Studio Announcements",retained_wire_count:3}];
          state.headlines=[{sourceName:"Bionic Stable Changelog",headline:"Bionic 1.2.9",date:"2026-12-24",url:"https://lmstudio.ai/changelog/bionic-v1.2.9"}];
          assert.equal(releaseGuideForSource("Bionic Stable Changelog"),desk);
          assert.equal(releaseGuideForSource("LM Studio Stable Changelog"),studio);
          assert.equal(configuredToolReleaseSource(phone),"");
          assert.equal(configuredToolReleaseSource(desk),"Bionic Stable Changelog");
          assert.match(toolReleaseLeadMarkup(desk),/First saved version date/);
          assert.match(toolReleaseLeadMarkup(desk),/Not a verified latest version/);
          assert.equal(toolReleasePreview(desk).retained,3);
          assert.equal(toolAnnouncementPreview(phone).source,"LM Studio Announcements");
          assert.deepEqual(announcementGuidesForSource("LM Studio Announcements").map(x=>x.id),["lm-studio","bionic-desktop","bionic-ios"]);
          state.tools.push({...desk});assert.equal(releaseGuideForSource("Bionic Stable Changelog"),null);
        """)
