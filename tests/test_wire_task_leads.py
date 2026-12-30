"""Wire task discovery is source-evidence filtering, never added scoring."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class WireTaskLeads(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_prospective_task_counts_and_other_facets_use_same_pool(self):
        self.check("""
          const rows=[
            {url:"https://x.test/1",sourceName:"Ollama Releases",headline:"TTS support",company:"Ollama"},
            {url:"https://x.test/2",sourceName:"Ollama Releases",headline:"Speech recognition",company:"Ollama"},
            {url:"https://x.test/3",sourceName:"Piper Releases",headline:"TTS model",company:"Piper"},
            {url:"https://x.test/4",sourceName:"Ollama Blog",headline:"TTS comparison",company:"Ollama"},
            {url:"https://x.test/5",sourceName:"Ollama Releases",headline:"No capability stated",atHomeUse:"TTS",company:"Ollama"}
          ];
          state.findingsByUrl=new Map([[rows[0].url,{}],[rows[1].url,{}]]);
          const opts={source:"Ollama Releases",eventType:"release",task:"tts"};
          const out=selectWireRows(rows,opts);
          assert.deepEqual(out.pool.map(x=>x.url),[rows[0].url]);
          assert.equal(out.taskTotal,3);assert.equal(out.taskAny,2);
          assert.equal(out.taskCounts.get("tts"),1);assert.equal(out.taskCounts.get("asr"),1);
          assert.equal(out.sourceCounts.get("Piper Releases"),1);
          assert.equal(out.sourceCounts.get("Ollama Blog"),0);
          assert.equal(out.eventCounts.get("release"),1);assert.equal(out.scoredCount,1);
          assert.equal(selectWireRows(rows,{...opts,onlyScored:true}).taskTotal,2);
          assert.deepEqual(selectWireRows(rows,{...opts,task:"any"}).pool.map(x=>x.url),[rows[0].url,rows[1].url]);
          assert.equal(selectWireRows(rows,{task:"image"}).pool.length,0);
          assert.equal(selectWireRows(rows,{}).pool.length,5);
        """)

    def test_catalog_task_evidence_and_shared_wire_view_separate_from_radar(self):
        self.check("""
          const row={url:"https://huggingface.co/example/model",sourceName:"Hugging Face: Trending GGUF",headline:"Synthetic model",signal:"20 likes; task tag: text-to-speech"};
          const bogus={...row,url:"https://x.test/bad"};
          assert.equal(selectWireRows([row,bogus],{task:"tts"}).pool.length,1);
          assert.match(wireTaskLeadMarkup(row,"tts"),/text-to-speech.*Catalog task tag/);
          assert.equal(wireTaskLeadMarkup(bogus,"tts"),"");
          assert.equal(wireTaskLeadMarkup(row,""),"");
          const data={task:"tts",eventType:"catalog",scope:"all"};
          assert.deepEqual(parseViewHash(makeSharedFragment("timeline",data)).shared,data);
          assert.ok(parseViewHash("#wire?v=1&task=bad").invalidView);
          state.filters.task="asr";
          assert.deepEqual(selectWireRows([row],{task:"tts"}).pool,[row]);
          assert.equal(state.filters.task,"asr");
        """)

    def test_reciprocal_radar_task_count_uses_only_task_and_search(self):
        self.check("""
          const rows=[
            {id:"a",headline:"MLX TTS",priority:"High",access:"Laptop"},
            {id:"b",headline:"MLX TTS",priority:"Medium",access:"Phone"},
            {id:"c",headline:"GGUF TTS",priority:"High"},
            {id:"d",headline:"MLX transcription",priority:"High"}
          ];
          state.filters.priority="High";state.filters.access="Laptop";state.filters.task="asr";
          assert.equal(wireTaskRadarCount(rows,"tts","MLX"),2);
          assert.equal(wireTaskRadarCount(rows,"any","MLX"),3);
          assert.equal(wireTaskRadarCount(rows,"tts","GGUF"),1);
          assert.equal(wireTaskRadarCount(rows,"not-valid","MLX"),0);
          assert.equal(wireTaskRadarCount(rows,"","MLX"),0);
          assert.equal(state.filters.task,"asr");
          const box={hidden:true},button={disabled:true,textContent:""};
          document.getElementById=id=>id==="wireTaskActions"?box:button;
          state.findings=rows;state.filters.search="MLX";
          renderWireTaskActions("tts");
          assert.equal(box.hidden,false);assert.equal(button.disabled,false);assert.match(button.textContent,/2 Radar leads/);
          renderWireTaskActions("image");
          assert.equal(button.disabled,true);assert.match(button.textContent,/0 Radar leads/);
          renderWireTaskActions("");
          assert(box.hidden);
        """)
