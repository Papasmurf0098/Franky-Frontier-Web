"""Curated task lenses, bounded recovery, and exact publisher-guide navigation."""
import shutil
import unittest
from pathlib import Path
from franky.scanner import load_tools
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class ToolWorkflows(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_workflow_roles_are_exact_ordered_and_not_inferred(self):
        self.check(r"""
          const rows=[{id:"piper",name:"Piper",access:"Laptop | Code"},
            {id:"fish-speech",name:"Fish Speech",access:"Laptop | Code"},
            {id:"docling",name:"Docling",access:"Laptop | Code"},{id:"other",name:"Docling transcription",access:"Phone"},
            {id:"llm-cli",name:"LLM CLI",access:"Laptop | Code"},{id:"mlx-audio",name:"MLX Audio",access:"Laptop | Code"}];
          state.tools=rows;
          const filter="workflow:narration";
          assert.deepEqual(selectToolRows(rows,filter).map(x=>x.id),["docling","llm-cli","fish-speech","mlx-audio","piper"]);
          assert.deepEqual(selectToolRows(rows,filter,"device:laptop","piper").map(x=>x.id),["piper"]);
          assert.equal(selectToolRows(rows,filter,"device:phone").length,0);
          assert.match(toolCard(rows[2],filter),/Workflow role: Convert source document/);
          assert.doesNotMatch(toolCard(rows[2]),/Workflow role:/);
          assert.match(toolFilterChoices(rows,filter).find(x=>x[1]===filter)[0],/5/);
          assert.match(toolWorkflowNote(filter),/not a tested pipeline/i);
          assert.deepEqual(selectToolRows([...rows,{...rows[0]}],filter).map(x=>x.id),["docling","llm-cli","fish-speech","mlx-audio"]);
          assert.deepEqual(parseViewHash(makeSharedFragment("tools",{filter,access:"device:laptop"})).shared,{filter,access:"device:laptop"});
          assert.equal(parseViewHash("#tools?v=1&filter=workflow:invented").invalidView,true);
          assert.match(toolFilterChoices([],filter).find(x=>x[1]===filter)[0],/0/);
        """)

    def test_all_workflow_ids_reference_actual_guides_and_roles(self):
        import json
        rows=[{"id":t["tool_id"],"name":t["tool_name"],"access":t["accessibility"]} for t in load_tools(Path(__file__).resolve().parents[1]/"config/foundational_tools.json")]
        self.check(f"state.tools={json.dumps(rows)};"+r"""
          assert.equal(TOOL_WORKFLOWS.size,10);
          assert.ok(TOOL_WORKFLOWS.has("workflow:python-models"));
          assert.deepEqual(selectToolRows(state.tools,"workflow:remote-agents","device:phone").map(x=>x.id),["bionic-ios"]);
          for(const [filter,group] of TOOL_WORKFLOWS){
            assert.equal(selectToolRows(state.tools,filter).length,group.roles.length);
            assert.equal(new Set(group.roles.map(([id])=>id)).size,group.roles.length);
            assert.ok(group.roles.every(([id,role])=>exactTool(id)&&role));
          }
          assert.deepEqual(selectToolRows(state.tools,"workflow:transcription").map(x=>x.id),["whisper","whisper-cpp","mlx-audio","google-ai-edge-eloquent"]);
          assert.deepEqual(selectToolRows(state.tools,"workflow:visual","device:phone").map(x=>x.id),["draw-things"]);
        """)

    def test_recovery_honors_every_remaining_filter(self):
        self.check(r"""
          const rows=[{id:"docling",name:"Docling",access:"Laptop | Code"},{id:"piper",name:"Piper",access:"Laptop | Code"},
            {id:"pocketpal",name:"PocketPal",access:"Phone | No-code"},{id:"draw-things",name:"Draw Things",access:"Both | No-code"}];
          const filters={filter:"workflow:narration",access:"device:phone",query:"piper"};
          assert.deepEqual(toolRecoveryChoices(rows,filters),[{key:"access",label:"access",count:1}]);
          assert.match(toolRecoveryMarkup(rows,filters),/Clear access \(1\)/);
          assert.doesNotMatch(toolRecoveryMarkup(rows,filters),/Clear tool type/);
          assert.equal(toolRecoveryMarkup(rows,{...filters,access:""}),"");
          assert.match(toolRecoveryMarkup(rows,{...filters,query:"unmatched"}),/No single filter removal/);
          assert.equal(toolRecoveryMarkup([],filters),"");
          assert.deepEqual(toolRecoveryChoices(rows,{filter:"workflow:narration",access:"device:phone",query:""}),[
            {key:"access",label:"access",count:2},{key:"filter",label:"tool type or workflow",count:2}
          ]);
        """)

    def test_shared_publisher_reverse_guides_are_explicit_not_release_claims(self):
        self.check(r"""
          const source={name:"Draw Things Announcements",status:"ok"},other={name:"Draw Things Blog",status:"ok"};
          state.sources=[source,other];
          state.tools=[{id:"draw-things",name:"Draw Things"},{id:"local-code",name:"Local Code by Draw Things"},{id:"ollama",name:"Ollama"}];
          assert.deepEqual(announcementGuidesForSource(source.name).map(x=>x.id),["draw-things","local-code"]);
          assert.equal(releaseGuideForSource(source.name),null);
          const markup=publisherGuideMarkup(source.name);
          assert.match(markup,/not product-specific/);
          assert.match(markup,/data-source-tool-guide="draw-things"/);
          assert.match(markup,/data-source-tool-guide="local-code"/);
          assert.match(sourceCard(source,0),/data-source-tool-guide="local-code"/);
          assert.equal(publisherGuideMarkup(other.name),"");
          state.tools.push({...state.tools[0]});
          assert.deepEqual(announcementGuidesForSource(source.name).map(x=>x.id),["local-code"]);
          state.sources=[];assert.equal(publisherGuideMarkup(source.name),"");
        """)
