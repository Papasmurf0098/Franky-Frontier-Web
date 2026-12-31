"""Source-event filters distinguish official project channels from catalogs and posts."""
import json
import shutil
import unittest
from pathlib import Path
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class WireEventTypes(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_configured_official_release_sources_use_exact_names(self):
        config=json.loads((Path(__file__).resolve().parents[1]/"config"/"sources.json").read_text())["sources"]
        names=[s["name"] for s in config if s.get("desk")=="Releases" and s.get("trust_tier")=="Tier 1" and s["name"].endswith("Releases")]
        self.assertGreater(len(names),0)
        self.check(f"""
            for (const name of {json.dumps(names)}) assert.equal(wireEventType({{sourceName:name}}),"release");
            assert.equal(wireEventType({{sourceName:"Hermes Agent Stable Releases"}}),"release");
            assert.equal(wireEventType({{sourceName:"PocketPal AI Releases"}}),"release");
            assert.equal(wireEventType({{sourceName:"Hugging Face: Trending GGUF"}}),"catalog");
            assert.equal(wireEventType({{sourceName:"OpenRouter: Free models"}}),"catalog");
            assert.equal(wireEventType({{sourceName:"Hugging Face: Daily papers"}}),"paper");
            assert.equal(wireEventType({{sourceName:"Hacker News: AI"}}),"discussion");
            assert.equal(wireEventType({{sourceName:"GitHub: New local AI"}}),"repo");
            assert.equal(wireEventType({{sourceName:"Other",headline:"Ollama release"}}),"other");
            assert.equal(wireEventType({{sourceName:"Ollama Releases impostor"}}),"other");
        """)

    def test_event_type_prospective_counts_combine_with_family_source_and_radar(self):
        self.check("""
            const rows=[
              {url:"https://x.test/a",sourceName:"Ollama Releases",company:"Ollama"},
              {url:"https://x.test/b",sourceName:"Ollama Blog",company:"Ollama"},
              {url:"https://x.test/c",sourceName:"Piper Releases",company:"Piper"},
              {url:"https://x.test/d",sourceName:"Hugging Face: Trending GGUF",company:"Hugging Face"}
            ];
            state.findingsByUrl=indexFindings([{id:"f",sourceUrl:rows[3].url},{id:"g",sourceUrl:rows[1].url}]);
            let out=selectWireRows(rows,{eventType:"release",family:"Ollama"});
            assert.deepEqual(out.pool.map(x=>x.url),[rows[0].url]);
            assert.equal(out.eventCounts.get("release"),1);assert.equal(out.eventCounts.get("other"),1);
            assert.equal(out.eventTotal,2);assert.equal(out.familyCounts.get("Piper"),1);
            assert.equal(out.sourceCounts.get("Ollama Blog"),0);assert.equal(out.scoredCount,0);
            out=selectWireRows(rows,{eventType:"catalog",onlyScored:true});
            assert.deepEqual(out.pool.map(x=>x.url),[rows[3].url]);
            assert.equal(out.eventCounts.get("other"),1);assert.equal(out.eventCounts.get("catalog"),1);
        """)

    def test_source_event_share_is_bounded_and_independent_from_radar(self):
        self.check("""
            const view=parseViewHash(makeSharedFragment("timeline",{eventType:"release",family:"Ollama",scope:"all"})).shared;
            assert.equal(view.eventType,"release");assert.equal(view.family,"Ollama");assert.equal(view.scope,"all");
            assert.ok(parseViewHash("#wire?v=1&eventType=anything").invalidView);
            assert.ok(parseViewHash("#radar?v=1&eventType=release").invalidView);
        """)
