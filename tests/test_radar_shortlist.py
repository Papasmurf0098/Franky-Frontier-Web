"""An explicit compact shortlist uses current results, source links and qualified evidence."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class RadarShortlist(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_shortlist_uses_current_filters_sort_and_limit_without_extra_search_text(self):
        self.check(r"""
            state.meta.generatedAt="2026-12-30T06:54:47Z";
            state.asOf=Date.parse(state.meta.generatedAt);
            state.sort="newest";
            state.filters.search="agent";
            state.filters.access="Laptop";
            state.findings=Array.from({length:15},(_,i)=>({
                id:String(i),headline:"Agent "+i,summary:"Description "+i,sourceUrl:"https://example.test/"+i,
                sourceName:"Example",sourceTier:"Tier 1",date:"2026-12-"+String(i+1).padStart(2,"0"),
                access:i===3?"Phone | Code":"Laptop | Code",priority:"High",score:4.5,atHomeUse:"Try a test workflow."
            }));
            const before=JSON.stringify(state.findings);
            const result=buildRadarShortlist();
            assert.equal(result.total,14);
            assert.equal(result.count,10);
            assert.match(result.text,/Snapshot: 2026-12-30T06:54:47Z/);
            assert.match(result.text,/First 10 of 14 matching findings/);
            assert.match(result.text,/Search applied \(query omitted\)/);
            assert.match(result.text,/Device: Laptop/);
            assert.match(result.text,/1\. Agent 14/);
            assert.match(result.text,/10\. Agent 5/);
            assert.doesNotMatch(result.text,/https:\/\/example.test\/4(?:\s|$)/);
            assert.equal(JSON.stringify(state.findings),before);
        """)

    def test_shortlist_rejects_bad_links_and_preserves_qualification(self):
        self.check(r"""
            state.meta.generatedAt="2026-12-30T06:54:47Z";
            state.findings=[
              {id:"a",headline:"<script>\nMLX discussion",summary:"Summary\nFake line\u0000",sourceName:"Hacker News: AI",
               sourceTier:"Tier 3",sourceUrl:"javascript:alert(1)",date:"",priority:"High",score:4.5,atHomeUse:"Check runtime."},
              {id:"b",headline:"Demo is free on OpenRouter",summary:"A model.",sourceName:"OpenRouter: Free models",
               sourceTier:"Tier 3",sourceUrl:"https://openrouter.ai/a/demo:free",date:"2026-12-29",priority:"Medium",score:4,atHomeUse:"Try a workflow."}
            ];
            const result=buildRadarShortlist();
            assert.equal(result.count,2);
            assert.doesNotMatch(result.text,/javascript:alert|<script>|\u0000/);
            assert.match(result.text,/MLX.*not verified support/);
            assert.match(result.text,/Community\/Tier 3 lead/);
            assert.match(result.text,/token rates at capture/);
            assert.match(result.text,/paid add-ons or fallbacks may charge/);
            assert.match(result.text,/Source URL: https:\/\/openrouter.ai\/a\/demo:free/);
            assert.match(result.text,/Date unknown/);
            assert.doesNotMatch(result.text,/\nFake line/);
        """)

    def test_empty_shortlist_does_not_create_fake_items(self):
        self.check(r"""
            state.findings=[];
            const result=buildRadarShortlist();
            assert.equal(result.count,0);
            assert.equal(result.total,0);
            assert.equal(result.text,"");
        """)

    def test_copy_shortlist_has_manual_fallback_and_no_automatic_clipboard_access(self):
        self.check(r"""
            state.meta.generatedAt="2026-12-30T06:54:47Z";
            state.findings=[{id:"a",headline:"A useful tool",date:"2026-12-30",priority:"High",score:4,
                              sourceUrl:"https://example.test/tool",sourceName:"Example"}];
            const status={hidden:true,textContent:""};
            const field={hidden:true,value:"",focus(){this.focused=true},select(){this.selected=true}};
            document.getElementById=id=>id==="radarShortlistStatus"?status:field;
            let copies=[];
            Object.defineProperty(globalThis,"navigator",{configurable:true,value:{clipboard:{writeText:async text=>copies.push(text)}}});
            (async()=>{
              assert.equal(copies.length,0);
              await copyRadarShortlist();
              assert.equal(copies.length,1);
              assert.match(copies[0],/A useful tool/);
              assert.match(status.textContent,/Copied 1 of 1/);
              assert.ok(field.hidden);
              navigator.clipboard.writeText=async()=>{throw new Error("denied")};
              await copyRadarShortlist();
              assert.equal(field.value,copies[0]);
              assert.ok(!field.hidden&&field.focused&&field.selected);
              assert.match(status.textContent,/manually/);
              state.findings=[];
              await copyRadarShortlist();
              assert.match(status.textContent,/No matching/);
              assert.ok(field.hidden);
            })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_exact_watchlist_context_copies_bounded_confirmation_needs(self):
        self.check(r"""
            state.findings=[
              {id:"a",headline:"Model",sourceUrl:"https://a.test/model",sourceName:"A",priority:"High",score:4.5},
              {id:"b",headline:"Model",sourceUrl:"https://b.test/model",sourceName:"B",priority:"High",score:4.2}
            ];
            state.watchByUrl=indexWatchlist([
              {sourceUrl:"https://a.test/model",category:"Momentum",needs:"Check actual device support"},
              {sourceUrl:"https://a.test/model",category:"Frontier Watch",needs:"Check access\n<hidden>\u0000"},
              {sourceUrl:"https://a.test/model",category:"Other",needs:"Third omitted"},
              {sourceUrl:"javascript:alert(1)",category:"Bad",needs:"Bad never shown"}
            ]);
            const text=buildRadarShortlist().text;
            assert.match(text,/Watchlist context: 3 recorded items .*not independent confirmation/);
            assert.match(text,/Needs confirmation \(Momentum\): Check actual device support/);
            assert.match(text,/Needs confirmation \(Frontier Watch\): Check access ‹hidden›/);
            assert.match(text,/1 more Watchlist item in details/);
            assert.doesNotMatch(text,/Third omitted|Bad never shown|<hidden>|\u0000/);
            assert.equal((text.match(/Watchlist context:/g)||[]).length,1);
            assert.doesNotMatch(text.split("2. Model")[1],/Needs confirmation/);
        """)
