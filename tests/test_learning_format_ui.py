"""Publisher format labels are sourced from validated stored evidence, not titles."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class LearningFormatUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check
    def test_radar_format_requires_exact_source_route_and_one_generated_flag(self):
        self.check("""
          const base={sourceName:"OpenAI News",sourceUrl:"https://openai.com/business/learn/example",
                      headline:"A guide to using an app",summary:"Original source",priority:"High",atHomeUse:"Try it",score:4.7};
          for(const [flag,format,label] of [["publisher_webinar","webinar","Publisher webinar"],
            ["publisher_demo","demo","Publisher demonstration"],["publisher_guide","guide","Publisher guide"]]){
            const row={...base,notes:"Flags: "+flag+". More context"};
            const saved=JSON.stringify(row);
            assert.equal(recordedPublisherLearningFormat(row),format);
            assert.match(metaLine(row),new RegExp(label));
            assert.match(friendlyNotes(row.notes,row),new RegExp(label));
            if(format==="webinar"||format==="demo")assert.match(practicalGuidance(row),/verify|check separately/i);
            else assert.equal(practicalGuidance(row),base.atHomeUse);
            assert.equal(JSON.stringify(row),saved);
          }
          assert.equal(recordedPublisherLearningFormat(base),"");
          assert.equal(recordedPublisherLearningFormat({...base,notes:"Source says publisher_webinar"}),"");
          assert.equal(recordedPublisherLearningFormat({...base,notes:"Flags: publisher_webinar, publisher_demo"}),"");
          assert.equal(recordedPublisherLearningFormat({...base,sourceName:"Other",notes:"Flags: publisher_webinar"}),"");
          assert.equal(recordedPublisherLearningFormat({...base,sourceUrl:"https://other.test/business/learn/example",notes:"Flags: publisher_webinar"}),"");
          assert.equal(recordedPublisherLearningFormat({...base,sourceUrl:"https://openai.com/index/story",notes:"Flags: publisher_webinar"}),"");
          assert.equal(radarContextGroup({...base,notes:"Flags: publisher_webinar"}),"webinar");
          assert.equal(radarContextGroup({...base,notes:"Flags: publisher_demo"}),"other");
          assert.equal(radarContextGroup({...base,notes:"Flags: publisher_guide"}),"other");
          state.findings=[{...base,id:"webinar",notes:"Flags: publisher_webinar"},{...base,id:"demo",sourceUrl:base.sourceUrl+"-demo",notes:"Flags: publisher_demo"}];
          state.filters={...RADAR_DEFAULT_FILTERS,context:"other"};
          assert.deepEqual(selectRadarRows(state.findings,"").matches.map(x=>x.id),["demo"]);
          assert.equal(selectRadarRows(state.findings,"").contextCounts.get("webinar"),1);
          assert.equal(parseViewHash(makeSharedFragment("radar",{context:"webinar"})).shared.context,"webinar");
        """)

    def test_wire_explicit_categories_are_distinct_from_release_or_publication_claims(self):
        self.check("""
          const base={sourceName:"OpenAI News",url:"https://openai.com/business/learn/example",headline:"Tool launch"};
          const webinar={...base,url:base.url+"-webinar",signal:"Publisher RSS format: webinar"};
          const demo={...base,url:base.url+"-demo",signal:"Feed modified 2026-12-01 (date reported at capture; publication date not supplied) · Publisher RSS format: demonstration"};
          const guide={...base,url:base.url+"-guide",signal:"Publisher RSS format: guide"};
          const unknown={...base,url:base.url+"-unknown",headline:"Webinar demo and guide"};
          assert.equal(wireEventType(webinar),"webinar");
          assert.equal(wireEventType(demo),"demo");
          assert.equal(wireEventType(guide),"guide");
          assert.equal(wireEventType(unknown),"other");
          assert.equal(wireEventType({...webinar,sourceName:"Other"}),"other");
          assert.equal(wireEventType({...webinar,url:"https://openai.com/index/example"}),"other");
          assert.equal(wireEventType({...webinar,signal:"Publisher RSS format: webinar · Publisher RSS format: guide"}),"other");
          const out=selectWireRows([webinar,demo,guide,unknown],{eventType:"webinar"});
          assert.deepEqual(out.pool.map(x=>x.url),[webinar.url]);
          assert.equal(out.eventCounts.get("demo"),1);
          assert.equal(out.eventCounts.get("guide"),1);
          assert.equal(parseViewHash(makeSharedFragment("timeline",{eventType:"guide",scope:"all"})).shared.eventType,"guide");
          assert.ok(parseViewHash("#radar?v=1&eventType=webinar").invalidView);
        """)
