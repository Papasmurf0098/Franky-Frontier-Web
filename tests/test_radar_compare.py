"""Explicit session-only comparisons preserve exact Radar identities and caveats."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class RadarCompare(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_exact_selection_cap_toggle_and_order(self):
        self.check(r"""
            const rows=Array.from({length:4},(_,i)=>({id:"f"+i,sourceUrl:"https://x.test/"+i,sourceName:"P",headline:"Finding "+i}));
            state.findings=rows;state.compareMode=true;
            assert.ok(toggleCompare(compareKey(rows[2])));
            assert.ok(toggleCompare(compareKey(rows[0])));
            assert.ok(toggleCompare(compareKey(rows[1])));
            assert.ok(!toggleCompare(compareKey(rows[3])));
            assert.deepEqual(comparedRows().map(x=>x.id),["f2","f0","f1"]);
            assert.ok(toggleCompare(compareKey(rows[0])));
            assert.ok(toggleCompare(compareKey(rows[3])));
            assert.deepEqual(comparedRows().map(x=>x.id),["f2","f1","f3"]);
            assert.ok(!toggleCompare(compareKey({...rows[0],sourceUrl:"https://x.test/foreign"})));
            assert.equal(compareKey({id:"x",sourceUrl:"javascript:alert(1)",sourceName:"P"}),"");
        """)

    def test_selection_is_not_filtered_and_changed_identity_is_removed(self):
        self.check(r"""
            const a={id:"a",headline:"Alpha",sourceUrl:"https://x.test/a",sourceName:"P"};
            const b={id:"b",headline:"Beta",sourceUrl:"https://x.test/b",sourceName:"P"};
            state.findings=[a,b];state.compareMode=true;
            toggleCompare(compareKey(a));toggleCompare(compareKey(b));
            state.filters.search="no match";
            assert.deepEqual(comparedRows().map(x=>x.id),["a","b"]);
            state.findings=[{...a,headline:"New saved title"},{...b,sourceName:"Other"}];
            assert.equal(pruneCompared(),1);
            assert.deepEqual(comparedRows().map(x=>x.headline),["New saved title"]);
            assert.equal(state.compareKeys.length,1);
        """)

    def test_comparison_cards_escape_text_and_label_evidence(self):
        self.check(r"""
            const a={id:"a",headline:"<script>bad</script>",sourceUrl:"https://x.test/a",sourceName:"P",score:25,priority:"High",date:"2026-12-30",access:"Laptop | Code | Runs locally",summary:"TTS model for Apple silicon",atHomeUse:"Try running it locally on your laptop."};
            state.findings=[a];state.compareMode=true;toggleCompare(compareKey(a));
            const markup=compareCard(a);
            assert.match(markup,/&lt;script&gt;bad&lt;\/script&gt;/);
            assert.doesNotMatch(markup,/<script>/);
            assert.match(markup,/Saved heuristic score/);
            assert.match(markup,/not a benchmark/i);
            assert.match(markup,/Recorded access/);
            assert.match(markup,/Task leads/);
            assert.match(markup,/not verified/);
            assert.match(markup,/Source/);
        """)

    def test_controls_are_opt_in_and_selected_shortlist_ignores_active_filters(self):
        self.check(r"""
            const a={id:"a",headline:"Useful Alpha",sourceUrl:"https://x.test/a",sourceName:"P",priority:"High",access:"Laptop | Code",score:31};
            const b={id:"b",headline:"Useful Beta",sourceUrl:"https://x.test/b",sourceName:"P",priority:"Low"};
            state.findings=[a,b];state.filters.search="secret query";
            assert.equal(compareButton(a),"");
            state.compareMode=true;
            assert.match(compareButton(a),/aria-pressed="false"/);
            toggleCompare(compareKey(b));toggleCompare(compareKey(a));
            assert.match(compareButton(a),/aria-pressed="true"/);
            assert.match(compareButton(a),/aria-label="Compare Useful Alpha"/);
            assert.match(compareButton(a),/data-compare-jump/);
            const result=buildRadarShortlist(comparedRows());
            assert.equal(result.count,2);assert.equal(result.total,2);
            assert.match(result.text,/Selected findings/);
            assert.match(result.text,/Recorded access/);
            assert.match(result.text,/Saved heuristic score/);
            assert.ok(result.text.indexOf("Useful Beta")<result.text.indexOf("Useful Alpha"));
            assert.doesNotMatch(result.text,/secret query/);
            assert.equal(buildRadarShortlist().count,0);
        """)
