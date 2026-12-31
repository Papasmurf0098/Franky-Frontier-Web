"""Exact source-specific release channel and first saved build date."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class LMStudioChangelogUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_version_build_date_and_later_observation_remain_distinct(self):
        self.check("""
          const [row]=normalizeHeadlines([{source_name:"LM Studio Stable Changelog",headline:"LM Studio 0.4.32 (Build 4)",date:"2026-12-19",published_at:"",
            captured_at:"2026-12-30T23:00:00Z",later_observed_at:"2026-12-31T04:00:00Z",
            signal:"Publisher listing: Build 4 dated 2026-12-31. First recorded build date retained; builds share this version URL. Not first release timestamp."}]);
          assert.equal(wireEventType(row),"release");
          assert.match(fixedLabel(row),/^First saved build date /);
          assert.match(sourceEventContextLabel(row),/First saved build date/);
          assert.match(captureSignalMarkup(row),/Build 4 dated 2026-12-31/i);
          assert.match(timelineStamp(row).label,/First saved build date/);
          assert.equal(row.precise,0);
          assert.equal(wireEventType({...row,sourceName:"LM Studio unofficial"}),"other");
          assert.equal(sourceEventLabel({...row,sourceName:"LM Studio unofficial"}),"");
        """)

    def test_exact_desktop_link_not_daemon_or_cli_inferred(self):
        self.check("""
          const gui={id:"lm-studio",name:"LM Studio"},daemon={id:"llmster",name:"llmster"},cli={id:"lm-studio-cli",name:"lms"};
          state.tools=[gui,daemon,cli];
          const source="LM Studio Stable Changelog";
          state.sources=[{name:source,retained_wire_count:3}];
          state.headlines=[{sourceName:source,headline:"LM Studio 0.4.32 (Build 3)",date:"2026-12-19",url:"https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.4.32"}];
          assert.equal(releaseGuideForSource(source),gui);
          assert.equal(configuredToolReleaseSource(gui),source);
          assert.equal(configuredToolReleaseSource(daemon),"");
          assert.equal(configuredToolReleaseSource(cli),"");
          assert.equal(toolReleasePreview(gui).retained,3);
          assert.match(toolReleaseLeadMarkup(gui),/First saved build date/);
          assert.match(toolReleaseLeadMarkup(gui),/Not a verified latest version/);
          state.sources=[];assert.equal(releaseGuideForSource(source),null);
        """)
