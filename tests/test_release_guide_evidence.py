"""Official release evidence requires exact configured channel and recorded URL."""
import json
import shutil
import unittest
from pathlib import Path
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class ReleaseGuideEvidence(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_source_and_release_path_not_generic_product_name(self):
        self.check(r"""
          const piper={id:"piper",name:"Piper"},bionic={id:"bionic-desktop",name:"Bionic Desktop"};
          state.tools=[piper,bionic,{id:"ollama",name:"Ollama"},{id:"docling",name:"Docling"}];
          const source={name:"Piper Releases",url:"https://github.com/OHF-Voice/piper1-gpl/releases.atom"};
          state.sources=[source,{name:"Bionic Stable Changelog",url:"https://lmstudio.ai/changelog"}];
          const item={sourceName:source.name,url:"https://github.com/OHF-Voice/piper1-gpl/releases/tag/v1.9.0",headline:"Ollama and Docling",summary:""};
          const refs=directGuideReferences(item);
          assert.deepEqual(refs.map(x=>[x.id,x.evidence]),[["piper","Exact official release channel"],["ollama","Headline mention"]]);
          assert.ok(refs[0].officialRelease);
          for(const url of ["https://github.com.evil.test/OHF-Voice/piper1-gpl/releases/tag/v1.9.0",
            "https://github.com/OHF-Voice/piper1-gpl/issues/1","https://github.com/other/piper1-gpl/releases/tag/v1.9.0",
            "https://github.com/OHF-Voice/piper1-gpl/releases/tag/v1.9.0?preview=1","https://github.com/OHF-Voice/piper1-gpl/releases/tag/v1.9.0-beta",
            "https://github.com/OHF-Voice/piper1-gpl/releases/tag/../v1.9.0","https://github.com/OHF-Voice/piper1-gpl/releases/tag/v1.9.0%2fother"])
            assert.equal(directGuideReferences({...item,url,headline:"Piper"}).length,0,url);
          assert.equal(directGuideReferences({...item,sourceName:"Other publisher",headline:"Piper"}).length,0);
          assert.equal(directGuideReferences({sourceName:"Bionic Stable Changelog",url:"https://lmstudio.ai/changelog/bionic-v1.2.9"})[0].id,"bionic-desktop");
          assert.equal(directGuideReferences({sourceName:"Bionic Stable Changelog",url:"https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.4.32"}).length,0);
        """)

    def test_cached_record_and_source_configuration_change_fail_closed(self):
        self.check(r"""
          const tool={id:"piper",name:"Piper"};
          state.tools=[tool];
          const source={name:"Piper Releases",url:"https://github.com/OHF-Voice/piper1-gpl/releases.atom"};
          state.sources=[source];
          const item={sourceName:source.name,url:"https://github.com/OHF-Voice/piper1-gpl/releases/tag/v1.9.0"};
          assert.equal(directGuideReferences(item).length,1);
          item.sourceName="Other";assert.equal(directGuideReferences(item).length,0);
          item.sourceName=source.name;assert.equal(directGuideReferences(item).length,1);
          source.url="https://example.test/releases.atom";assert.equal(directGuideReferences(item).length,0);
          source.url="https://github.com/OHF-Voice/piper1-gpl/releases.atom";
          state.sources.push({...source});assert.equal(directGuideReferences(item).length,0);
          state.sources.pop();assert.equal(directGuideReferences(item).length,1);
          state.tools.push({...tool});assert.equal(directGuideReferences(item).length,0);
        """)

    def test_release_filter_counts_copy_and_exact_reference_precedence(self):
        self.check(r"""
          const url="https://github.com/OHF-Voice/piper1-gpl/releases/tag/v1.9.0";
          state.tools=[{id:"piper",name:"Piper",officialUrl:url},{id:"ollama",name:"Ollama"}];
          state.sources=[{name:"Piper Releases",url:"https://github.com/OHF-Voice/piper1-gpl/releases.atom"}];
          const records=[{url,sourceName:"Piper Releases",headline:"Ollama"},
            {url:"https://example.test/a",sourceName:"Other",headline:"Ollama"},
            {url:"https://example.test/b",sourceName:"Piper Releases",headline:"Piper"}];
          const ref=directGuideReferences(records[0])[0];
          assert.equal(ref.id,"piper");assert.ok(ref.officialRelease);
          assert.ok(ref.evidence.includes("Exact guide reference URL"));
          const selection=selectWireRows(records,{guide:"release"});
          assert.equal(selection.guideRelease,1);assert.equal(selection.guideAny,2);
          assert.deepEqual(selection.pool,[records[0]]);
          assert.ok(guideFilterChoices(selection,"release","headlines").some(([label,value])=>value==="release"&&label.endsWith("(1)")));
          assert.equal(parseViewHash(makeSharedFragment("timeline",{guide:"release",scope:"all"})).shared.guide,"release");
          state.headlines=records;
          assert.equal(guideNewsCounts().get("piper").wire,1);
          assert.match(buildWireReadingList({rows:[records[0]]}).text,/Official release channel/i);
        """)

    def test_registry_covers_exact_configured_mapped_channels(self):
        config=json.loads((Path(__file__).resolve().parents[1]/"config/sources.json").read_text())
        self.check(r"""
          const configured="""+json.dumps(config["sources"])+r""";
          state.sources=configured;
          for(const [id,name] of TOOL_RELEASE_SOURCES){
            const rule=DIRECT_GUIDE_RELEASE_RULES.get(id);
            assert.ok(rule, name);
            assert.equal(configured.filter(s=>s.name===name&&s.url===rule.configured).length,1,name);
          }
          assert.equal(DIRECT_GUIDE_RELEASE_RULES.size,TOOL_RELEASE_SOURCES.size);
        """)
