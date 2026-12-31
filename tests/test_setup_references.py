"""Curated setup links survive the legacy shelf field and never imply model fit."""
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard

class SetupReferenceConfig(unittest.TestCase):
    def test_curated_sources_and_fish_runtime_distinction(self):
        from urllib.parse import urlsplit
        rows={t["tool_id"]:t for t in load_tools(Path(__file__).resolve().parents[1]/"config/foundational_tools.json")}
        counts=0
        for tool in rows.values():
            refs=[line for line in tool["why_foundational"].splitlines() if line.startswith("Setup reference: ")]
            self.assertLessEqual(len(refs),4)
            self.assertTrue(tool["why_foundational"].splitlines()[-1].startswith("Official source: https://"))
            self.assertEqual(len(set(refs)),len(refs))
            for ref in refs:
                label,url=ref.removeprefix("Setup reference: ").split(" | ",1)
                self.assertTrue(label)
                parsed=urlsplit(url)
                self.assertEqual(parsed.scheme,"https")
                self.assertIsNone(parsed.username)
            counts+=len(refs)
        self.assertGreaterEqual(counts,20)
        fish=rows["fish-speech"]["why_foundational"]
        self.assertIn("NVIDIA",fish)
        self.assertIn("separate MLX Audio",fish)
        self.assertIn("https://speech.fish.audio/inference/",fish)
        self.assertIn("fish-drama3.md",rows["mlx-audio"]["why_foundational"])
        self.assertIn("https://llm.datasette.io/en/stable/logging.html",rows["llm-cli"]["why_foundational"])
        self.assertIn("https://getlocalcode.app/docs/permissions/",rows["local-code"]["why_foundational"])

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class SetupReferenceUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_legacy_text_and_exact_trailing_reference_block(self):
        self.check(r"""
          const [row,old,bad]=normalizeTools([
            {tool_id:"example",tool_name:"Example",why_foundational:"Plain caveat\nSetup reference: CLI & models | https://example.test/cli\nSetup reference: <permissions> | https://example.test/permissions\nSetup reference: Insecure | http://example.test/unsafe\nSetup reference: Duplicated URL | https://example.test/cli\nSetup reference: Credential | https://user:pass@example.test/path\nOfficial source: https://example.test/"},
            {tool_id:"old",tool_name:"Old",why_foundational:"Legacy caveat"},
            {tool_id:"bad",tool_name:"Bad",why_foundational:"Reason\nSetup reference: Fake | https://example.test/good\nOfficial source: javascript:alert(1)"}
          ]);
          assert.equal(row.why,"Plain caveat");assert.equal(old.why,"Legacy caveat");
          assert.deepEqual(row.references,[{label:"CLI & models",url:"https://example.test/cli"},{label:"<permissions>",url:"https://example.test/permissions"}]);
          assert.deepEqual(old.references,[]);assert.deepEqual(bad.references,[]);
          state.tools=[row,old,bad];
          for(const html of [toolCard(row),toolCompareCard({id:row.id,tool:row})]){
            assert.match(html,/CLI &amp; models/);assert.match(html,/&lt;permissions&gt;/);
            assert.match(html,/href="https:\/\/example.test\/permissions"/);
            assert.doesNotMatch(html,/Insecure|Credential|Duplicated URL|Setup reference:|<permissions>/);
          }
          assert.doesNotMatch(toolCard(bad),/href=/);
          assert.doesNotMatch(toolCard({id:"bad",name:"Other",officialUrl:"javascript:alert(1)",references:[{label:"Bad",url:"https://user:pass@example.test/"}]}),/href=/);
          const prose=toolReference("Setup reference: This is prose\nAnother line\nOfficial source: https://example.test/");
          assert.match(prose.why,/This is prose/);assert.deepEqual(prose.references,[]);
        """)

    def test_reference_bounds_dedupe_and_comparison_export(self):
        self.check(r"""
          const tool={id:"a",name:"A",officialUrl:"https://example.test/",references:[
              {label:"CLI",url:"https://example.test/cli"},{label:"cli",url:"https://example.test/duplicate"},
              {label:"Unicode",url:"https://example.test/\u0000"},{label:"unsafe control\u202e",url:"https://example.test/control"},
              ...Array.from({length:9},(_,i)=>({label:"Guide "+i,url:"https://example.test/"+i}))]};
          assert.equal(validToolReferences(tool.references,tool.officialUrl).length,4);
          state.tools=[tool,{id:"b",name:"B"}];state.toolCompareIds=["a","b"];
          const notes=buildToolComparisonNotes();
          assert.match(notes.text,/Setup reference: CLI: https:\/\/example.test\/cli/);
          assert.doesNotMatch(notes.text,/duplicate|control|example.test\/8/);
          assert.equal((notes.text.match(/Setup reference:/g)||[]).length,4);
        """)

    def test_distinct_implementation_links_not_provider_connections(self):
        self.check(r"""
          const fish={id:"fish-speech",name:"Fish Speech"},mlx={id:"mlx-audio",name:"MLX Audio"};
          state.tools=[fish,mlx];
          assert.match(toolImplementationMarkup(fish),/separate Apple Silicon implementation/i);
          assert.match(toolImplementationMarkup(fish),/data-tool-related="mlx-audio"/);
          assert.match(toolImplementationMarkup(mlx),/data-tool-related="fish-speech"/);
          assert.equal(toolConnectionRows(fish).length,0);
          state.tools.push({...mlx});
          assert.equal(toolImplementationMarkup(fish),"");
        """)

    def test_delayed_note_copy_cannot_restore_changed_reference_same_selection(self):
        self.check(r"""
          const status={textContent:""},field={hidden:true,value:"",focus(){throw Error("stale focus")},select(){}},output={hidden:true};
          document.getElementById=id=>id==="toolCompareNotesStatus"?status:id==="toolCompareNotesText"?field:output;
          let reject;
          Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{writeText:()=>new Promise((_,r)=>reject=r)}}});
          state.tools=[{id:"a",name:"A",officialUrl:"https://example.test/",references:[{label:"Old",url:"https://example.test/old"}]},{id:"b",name:"B"}];state.toolCompareIds=["a","b"];
          (async()=>{
            const copy=copyToolComparisonNotes();
            state.tools[0].references=[{label:"New",url:"https://example.test/new"}];
            reject(Error("Clipboard unavailable"));
            await copy;
            assert.equal(field.value,"");assert(field.hidden);
          })().catch(e=>{console.error(e);process.exitCode=1});
        """)
