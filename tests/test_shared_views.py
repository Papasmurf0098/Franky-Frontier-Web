"""Explicit versioned view links are bounded, exact, and inert on malformed input."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class SharedViews(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_radar_fragment_round_trips_all_supported_choices_and_search(self):
        self.check("""
            const data={view:"local",priority:"High",access:"Laptop",barrier:"Low-code",
                category:"AI & tools / 日本語",mention:"gguf",period:"30",repeat:"repeat",
                runId:"FF-2026-12-30-064508",search:'"local model" + 4B & C#',sort:"newest",layout:"list"};
            const fragment=makeSharedFragment("radar",data);
            assert.ok(fragment.startsWith("#radar?v=1&"));
            assert.equal(fragment.includes("日本語"),false);
            const decoded=parseViewHash(fragment);
            assert.equal(decoded.page,"radar");
            assert.equal(decoded.anchor,"findings");
            assert.deepEqual(decoded.shared,data);
            assert.equal(decoded.invalidView,undefined);
        """)

    def test_wire_exact_chart_slot_preserves_half_open_dst_boundaries(self):
        self.check("""
            const start=Date.parse("2026-11-01T04:00:00Z"),end=Date.parse("2026-11-02T05:00:00Z");
            const data={period:"slot",start:String(start),end:String(end),desk:"Research",
                source:"Hugging Face: Daily papers",scope:"all",scored:"1",summaries:"0",search:"paper + model"};
            const parsed=parseViewHash(makeSharedFragment("timeline",data));
            assert.deepEqual(parsed.shared,data);
            assert.equal(parsed.timeline,true);
            const range=sharedRange(parsed.shared);
            assert.equal(range.start,start);
            assert.equal(range.end,end);
            assert.equal(range.hourly,false);
            assert.ok(inRange({when:end-1},range));
            assert.ok(!inRange({when:end},range));
            const hourly=sharedRange({start:String(start),end:String(start+3600000),precise:"1"});
            assert.ok(hourly.hourly);
            assert.ok(!inRange({when:start+1},hourly));
            assert.ok(inRange({precise:start+1},hourly));
        """)

    def test_bare_routes_and_unrelated_fragment_are_unchanged(self):
        self.check("""
            assert.deepEqual(parseViewHash("#wire"),{page:"wire",anchor:""});
            assert.deepEqual(parseViewHash("#timeline"),{page:"wire",anchor:"",timeline:true});
            assert.deepEqual(parseViewHash("#desk-Labs"),{page:"wire",anchor:"desk-Labs"});
            assert.deepEqual(parseViewHash("#scan-memo"),{page:"radar",anchor:"scan-memo"});
            assert.equal(parseViewHash("#main"),null);
            assert.equal(parseViewHash("#%ZZ"),null);
        """)

    def test_invalid_shared_state_is_rejected_atomically(self):
        self.check("""
            for(const hash of ["#radar?v=2&priority=High","#radar?v=1&priority=High&priority=Low",
                "#radar?v=1&priority=High&junk=1","#radar?v=1&priority=Bad",
                "#radar?v=1&search=%ZZ","#radar?v=1&search=%FF","#radar?v=1&search=%00",
                "#radar?v=1&search="+ "x".repeat(257),"#radar?v=1&mention=unknown",
                "#wire?v=1&scope=unknown","#wire?v=1&desk=Fake","#wire?v=1&start=1",
                "#wire?v=1&period=slot&start=1&end=2",
                "#wire?v=1&period=slot&start=1793000000000&end=1793999999999",
                "#wire?v=1&period=7&start=1793000000000&end=1793000010000",
                "#wire?v=1&period=slot&start=1793000000000&end=1793007200000&precise=1",
                "#wire?v=1&scored=0","#wire?v=1&search="+ "x".repeat(4400)]) {
              const result=parseViewHash(hash);
              assert.equal(result.invalidView,true,hash);
              assert.equal(result.shared,undefined,hash);
            }
            assert.throws(()=>makeSharedFragment("radar",{priority:"Bad"}),/link|filter/i);
            assert.equal(parseViewHash("#home?v=1"),null);
        """)

    def test_untrusted_dynamic_values_are_data_not_markup_or_external_navigation(self):
        self.check("""
            const data={source:'<img src=x> & "news"',search:'javascript:alert(1) #?&'};
            const hash=makeSharedFragment("wire",data);
            assert.ok(hash.startsWith("#wire?v=1"));
            assert.ok(!hash.includes("<img"));
            assert.deepEqual(parseViewHash(hash).shared,data);
            assert.equal(parseViewHash("#https://evil.test?v=1"),null);
        """)

    def test_saved_shared_dynamic_filter_remains_explicit_when_missing(self):
        self.check("""
            const opts=[];
            global.Option=function(text,value){this.text=text;this.value=value};
            els.runFilter={innerHTML:"",value:""};
            els.categoryFilter={value:"",replaceChildren(...choices){opts.splice(0,opts.length,...choices)}};
            state.findings=[{runId:"FF-2026-12-30-064508",category:"Local Models"}];
            state.filters.runId="FF-2025-01-01-000000";
            state.filters.category="Old category";
            state.sharedSelection={runId:state.filters.runId,category:state.filters.category};
            populateRunFilter();populateCategoryFilter();
            assert.equal(state.filters.runId,"FF-2025-01-01-000000");
            assert.match(els.runFilter.innerHTML,/not in this edition/);
            assert.equal(state.filters.category,"Old category");
            assert.ok(opts.some(o=>o.value==="Old category"&&o.text.includes("not in this edition")));
            state.sharedSelection={};
            populateRunFilter();populateCategoryFilter();
            assert.equal(state.filters.runId,"");assert.equal(state.filters.category,"");
        """)

    def test_copy_is_explicit_and_manual_fallback_preserves_exact_link(self):
        self.check("""
            const status={hidden:true,textContent:""};
            const input={hidden:true,value:"",focus(){this.focused=true},select(){this.selected=true}};
            document.getElementById=id=>id==="radarShareStatus"?status:input;
            global.window={location:{href:"https://example.test/repo/?tracking=skip#radar"}};
            Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{}}});
            let copied=[];
            navigator.clipboard.writeText=async link=>copied.push(link);
            state.filters.mention="gguf";state.filters.search="local + model";
            (async()=>{
              assert.equal(copied.length,0);
              await copySharedView("radar");
              assert.equal(copied.length,1);
              const link=copied[0];
              assert.equal(new URL(link).search,"");
              assert.equal(parseViewHash(new URL(link).hash).shared.search,"local + model");
              assert.equal(parseViewHash(new URL(link).hash).shared.mention,"gguf");
              assert.equal(window.location.href,"https://example.test/repo/?tracking=skip#radar");
              assert.match(status.textContent,/copied/);
              navigator.clipboard.writeText=async()=>{throw new Error("not allowed")};
              await copySharedView("radar");
              assert.equal(input.value,link);
              assert.equal(input.hidden,false);
              assert.ok(input.focused&&input.selected);
              assert.match(status.textContent,/manually/);
              state.filters.search="x".repeat(257);
              await copySharedView("radar");
              assert.match(status.textContent,/shorter search/);
              assert.equal(input.hidden,true);
            })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_wire_copy_uses_successful_full_scope_and_exact_chart_interval(self):
        self.check("""
            const controls={
              wirePeriod:{value:"slot"},wireDesk:{value:"Labs"},wireSource:{value:"Example News"},
              wireScored:{getAttribute:()=>"true"},wireWatched:{getAttribute:()=>"true"},wireObserved:{getAttribute:()=>"true"},showSummaries:{checked:false}
            };
            document.getElementById=id=>controls[id];
            state.timeline=true;
            state.wireFull=true;
            state.range={start:1793000000000,end:1793003600001,hourly:true,label:"Chart bucket"};
            state.filters.search="model";
            const data=makeSharedFragment("timeline",currentSharedValues("wire"));
            const parsed=parseViewHash(data).shared;
            assert.equal(parsed.scope,"all");
            assert.equal(parsed.scored,"1");
            assert.equal(parsed.watched,"1");
            assert.equal(parsed.observed,"1");
            assert.equal(parsed.summaries,"0");
            assert.equal(parsed.start,"1793000000000");
            assert.equal(parsed.end,"1793003600001");
            assert.equal(parsed.precise,"1");
            state.wireFull=false;
            assert.equal(parseViewHash(makeSharedFragment("timeline",currentSharedValues("wire"))).shared.scope,undefined);
        """)
