"""Counts describe the same exact candidate set the Wire can display."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class WireFacets(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_prospective_source_counts_exclude_only_selected_source(self):
        self.check("""
            const rows=normalizeHeadlines([
              {url:"https://x.test/1",headline:"Local model",source_name:"A",desk:"Industry",date:"2026-11-04"},
              {url:"https://x.test/2",headline:"Local model",source_name:"B",desk:"Industry",date:"2026-11-03"},
              {url:"https://x.test/3",headline:"Local model",source_name:"B",desk:"Research",date:"2026-11-04"},
              {url:"https://x.test/4",headline:"Cloud model",source_name:"C",desk:"Industry",date:"2026-11-04"},
              {url:"https://x.test/5",headline:"Local model",source_name:"B",desk:"Industry",date:"2026-10-20"}
            ]);
            state.filters.search='"local model"';
            state.findingsByUrl=new Map([[rows[0].url,{}],["https://x.test/2",{}]]);
            const opts={source:"A",desk:"Industry",range:{start:parseDay("2026-11-01").getTime(),end:parseDay("2026-11-05").getTime()},onlyScored:false};
            const selected=selectWireRows(rows,opts);
            assert.deepEqual(selected.pool.map(x=>x.url),["https://x.test/1"]);
            assert.deepEqual(Array.from(selected.sourceCounts).sort(),[["A",1],["B",1],["C",0]]);
            assert.equal(selected.potentialTotal,2);
            assert.equal(selected.scoredCount,1);
            const other=selectWireRows(rows,{...opts,source:"B",onlyScored:true});
            assert.deepEqual(other.pool.map(x=>x.url),["https://x.test/2"]);
            assert.deepEqual(Array.from(other.sourceCounts).sort(),[["A",1],["B",1],["C",0]]);
            assert.equal(other.potentialTotal,2);
        """)

    def test_radar_facet_counts_use_exact_urls_and_retain_zero_choices(self):
        self.check("""
            const rows=normalizeHeadlines([
              {url:"https://x.test/a",headline:"Same title",source_name:"A",desk:"Research"},
              {url:"https://x.test/b",headline:"Same title",source_name:"B",desk:"Research"},
              {url:"https://x.test/c",headline:"Different title",source_name:"A",desk:"Research"}
            ]);
            state.findingsByUrl=new Map([["https://x.test/a",{}]]);
            const opts={source:"B",desk:"",range:null,onlyScored:true};
            const result=selectWireRows(rows,opts);
            assert.equal(result.scoredCount,0);
            assert.deepEqual(result.pool,[]);
            assert.equal(result.potentialTotal,1);
            assert.deepEqual(Array.from(result.sourceCounts).sort(),[["A",1],["B",0]]);
        """)

    def test_search_compiles_once_per_distinct_query(self):
        self.check("""
            state.filters.search='NEW "local model"';
            const terms=compiledSearchTerms();
            assert.deepEqual(terms,["new","local model"]);
            const item={headline:"New local model",sourceName:"A"};
            for(let i=0;i<20;i++) assert.ok(matchesSearch(item));
            assert.equal(compiledSearchTerms(),terms);
            state.filters.search='missing';
            assert.notEqual(compiledSearchTerms(),terms);
            assert.ok(!matchesSearch(item));
            state.filters.search='';
            assert.ok(matchesSearch(item));
        """)

    def test_selection_matches_previous_filter_logic_across_combined_states(self):
        self.check("""
            const rows=normalizeHeadlines(Array.from({length:180},(_,i)=>({
              url:"https://x.test/"+i,headline:i%3?"Local model":"Cloud app",
              source_name:["A","B","C"][i%3],desk:["Industry","Research"][i%2],
              date:i%5===0?"":i%5===1?"2026-11-01":"2026-11-04",
              captured_at:"2026-11-03T12:00:00Z"
            })));
            state.findingsByUrl=new Map(rows.filter((_,i)=>i%4===0).map(x=>[x.url,{}]));
            state.asOf=Date.parse("2026-11-04T12:00:00Z");
            for(const source of ["","A","B","C","absent"]) for(const desk of ["","Industry","Research"])
            for(const range of [null,periodRange(1),periodRange(7)]) for(const onlyScored of [false,true])
            for(const search of ["","local",'"cloud app"',"missing"]) {
              state.filters.search=search;
              const prior=rows.filter(x=>(!source||x.sourceName===source)&&(!desk||x.desk===desk)&&(!range||inRange(x,range))&&matchesSearch(x));
              const scored=prior.filter(x=>state.findingsByUrl.has(x.url));
              const expected=onlyScored?scored:prior;
              const actual=selectWireRows(rows,{source,desk,range,onlyScored});
              assert.deepEqual(actual.pool.map(x=>x.url),expected.map(x=>x.url));
              assert.equal(actual.scoredCount,scored.length);
            }
        """)

    def test_zero_latest_source_has_an_honest_link_to_retained_wire(self):
        self.check("""
            const html=sourceCard({name:'<img src=x>',status:"not_modified"},0);
            assert.match(html,/data-retained-source="&lt;img src=x&gt;"/);
            assert.match(html,/Search retained Wire/);
            assert.doesNotMatch(html,/[0-9]+ on the wire|<img/);
            assert.match(sourceCard({name:"Example",status:"ok"},3),/3 on the wire/);
        """)

    def test_explicit_source_selection_does_not_silently_broaden_when_absent(self):
        self.check("""
            global.Option=function(text,value){this.text=text;this.value=value};
            const select={options:[{text:"All sources",value:""}],value:"",add(option){this.options.push(option)}};
            document.getElementById=id=>select;
            chooseWireSource("Archive only");
            assert.equal(select.value,"Archive only");
            assert.equal(select.options.length,2);
            chooseWireSource("Archive only");
            assert.equal(select.options.length,2);
            chooseWireSource("");
            assert.equal(select.value,"");
        """)
