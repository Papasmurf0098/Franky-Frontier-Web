"""One headline search can explicitly discover other saved collections."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class CrossCollectionSearch(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_phrase_search_agrees_with_destination_not_fuzzy_terms(self):
        self.check(r"""
          const watch=[{id:"a",item:"Local audio model"},{id:"b",item:"Local model for audio"}];
          const tools=[{id:"a",name:"Local Audio",useCase:"Run audio models"},{id:"b",name:"Audio Local"}];
          const sources=[{name:"Local Audio",status:"ok"},{name:"Audio Local",status:"ok"}];
          assert.equal(matchesWatchQuery(watch[0],'"local audio"'),true);
          assert.equal(matchesWatchQuery(watch[1],'"local audio"'),false);
          assert.equal(matchesToolQuery(tools[0],'"local audio"'),true);
          assert.equal(matchesToolQuery(tools[1],'"local audio"'),false);
          assert.deepEqual(selectSourceHealth(sources,'"local audio"',false).map(s=>s.name),["Local Audio"]);
          assert.deepEqual(selectWatchRows(watch,{query:'"local audio"'}).matches.map(x=>x.id),["a"]);
          assert.deepEqual(selectToolRows(tools,"","",'"local audio"').map(x=>x.id),["a"]);
          assert.deepEqual(collectionSearchCounts('"local audio"',watch,tools,sources),{watchlist:1,tools:1,sources:1});
          assert.deepEqual(collectionSearchCounts("audio local",watch,tools,sources),{watchlist:2,tools:2,sources:2});
          assert.deepEqual(selectToolRows(tools,"","","loc aud").map(x=>x.id),["a","b"]);
        """)

    def test_exact_urls_keep_existing_identity_lookup_without_other_collection_buttons(self):
        self.check(r"""
          const url="https://example.test/item";
          const watch=[{id:"a",sourceUrl:url,item:"Test"},{id:"b",sourceUrl:url+"-other",item:url}];
          assert.equal(matchesWatchQuery(watch[0],url),true);
          assert.equal(matchesWatchQuery(watch[1],url),false);
          assert.equal(collectionSearchCounts(url,watch,[],[]),null);
          assert.equal(collectionSearchCounts('""',watch,[],[]),null);
          assert.equal(collectionSearchCounts("   ",watch,[],[]),null);
          assert.deepEqual(collectionSearchCounts("x".repeat(121),watch,[],[]),{watchlist:0,tools:null,sources:0});
        """)

    def test_no_change_to_other_filters_or_scope_when_counting(self):
        self.check(r"""
          state.watchlist=[{id:"w",item:"Ollama"}];
          state.tools=[{id:"ollama",name:"Ollama"}];state.sources=[{name:"Ollama Releases",status:"ok"}];
          state.filters.search="Ollama";state.watchFilters.priority="High";state.toolAccessFilter="device:phone";state.sourceHealthQuery="Unrelated";
          state.watchScope="all";state.toolCompareIds=["ollama","piper"];
          const before=JSON.stringify([state.filters,state.watchFilters,state.toolAccessFilter,state.sourceHealthQuery,state.watchScope,state.toolCompareIds]);
          assert.deepEqual(collectionSearchCounts(state.filters.search),{watchlist:1,tools:1,sources:1});
          assert.equal(JSON.stringify([state.filters,state.watchFilters,state.toolAccessFilter,state.sourceHealthQuery,state.watchScope,state.toolCompareIds]),before);
          assert.deepEqual(collectionSearchCounts("no match"),{watchlist:0,tools:0,sources:0});
        """)

    def test_tool_quoted_tokens_normalize_punctuation_and_accent_without_relaxing_phrase(self):
        self.check(r"""
          const row={id:"mlx",name:"MLX Audio",useCase:"Café für TTS / local speech"},
            other={id:"other",name:"Audio MLX",useCase:"local model for speech"};
          assert.equal(matchesToolQuery(row,'"mlx audio"'),true);
          assert.equal(matchesToolQuery(other,'"mlx audio"'),false);
          assert.equal(matchesToolQuery(row,'"cafe fur" tts'),true);
          assert.equal(matchesToolQuery(row,'"local speech"'),true);
          assert.equal(matchesToolQuery(other,'"local speech"'),false);
          assert.equal(matchesToolQuery(row,'"loc speech"'),false);
          assert.deepEqual(selectToolRows([other,row],"","","mlx audio").map(x=>x.id),["mlx","other"]);
          const reversed={id:"reversed",name:"Audio MLX",why:"MLX Audio comparison"},
            actual={id:"actual",name:"Tool for MLX Audio"},use={id:"use",name:"Other",useCase:"MLX Audio workflows"};
          assert.deepEqual(selectToolRows([reversed,use,actual],"","",'"mlx audio"').map(x=>x.id),["actual","use","reversed"]);
        """)
