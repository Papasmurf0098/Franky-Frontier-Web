"""Pasted saved URLs retain path case and use exact identity without any requests."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class ExactURLSearch(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_url_query_is_case_sensitive_and_not_a_summary_mention(self):
        self.check("""
          const url="https://huggingface.co/Owner/Model-GGUF?view=Files";
          const items=[{id:"a",sourceUrl:url,headline:"Model"},{id:"b",sourceUrl:url.toLowerCase(),headline:"Model"},
                       {id:"c",sourceUrl:"https://x.test/c",summary:url},{id:"d",url:url,headline:"Renamed Wire"}];
          assert.equal(exactSearchUrl("  "+url+"  "),url);
          assert.equal(exactSearchUrl("https://user:secret@example.test/"),"");
          assert.equal(exactSearchUrl("javascript:alert(1)"),"");
          assert.equal(exactSearchUrl(url+" extra"),"");
          state.filters.search=url;
          assert.deepEqual(items.filter(x=>matchesSearch(x)).map(x=>x.id),["a","d"]);
          assert.ok(!matchesSearch(items[0],url+"#other"));
          assert.ok(matchesSearch(items[0],"MODEL"));
        """)

    def test_exact_identity_applies_to_current_and_broader_radar_matches(self):
        self.check("""
          const a={id:"a",sourceUrl:"https://x.test/Case",headline:"Original",access:"Laptop"};
          const b={id:"b",sourceUrl:"https://x.test/case",headline:"Other",access:"Phone"};
          state.findings=[a,b];state.filters={...RADAR_DEFAULT_FILTERS,search:a.sourceUrl,access:"Phone"};
          assert.equal(selectRadarRows(state.findings,"").matches.length,0);
          assert.deepEqual(wireRadarMatchCounts(state.findings,""),{total:1,filtered:0});
          assert.deepEqual(selectWireRows([{url:a.sourceUrl},{url:b.sourceUrl}],{}).pool.map(x=>x.url),[a.sourceUrl]);
          assert.equal(parseViewHash(makeSharedFragment("radar",{search:a.sourceUrl})).shared.search,a.sourceUrl);
        """)

    def test_watchlist_exact_url_lookup_is_independent_from_title(self):
        self.check("""
          const a={id:"a",item:"Alpha",sourceUrl:"https://x.test/Case"},b={id:"b",item:"Alpha",sourceUrl:"https://x.test/case"};
          state.watchlist=[a,b];state.watchByUrl=indexWatchlist(state.watchlist);
          assert.deepEqual(selectWatchRows(state.watchlist,{query:a.sourceUrl}).matches.map(x=>x.id),["a"]);
          assert.equal(selectWatchRows(state.watchlist,{query:"ALPHA"}).matches.length,2);
          state.filters.search=a.sourceUrl;
          assert.deepEqual(exactWatchSearchRows().map(x=>x.id),["a"]);
          state.filters.search="Alpha";assert.equal(exactWatchSearchRows().length,0);
        """)
