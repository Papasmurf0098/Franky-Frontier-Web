"""Full retained Wire is an optional, generation-matched static supplement."""
import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from franky.site import WIRE_SUPPLEMENT_VERSION, build_site
from franky.store import HEADLINES_PER_DESK
from .helpers import FIXED_NOW, temp_store
from . import test_dashboard_logic as dashboard


class WirePublication(unittest.TestCase):
    def test_default_payload_unchanged_and_supplement_contains_only_omitted_rows(self):
        store = temp_store(self)
        with store.transaction() as conn:
            for desk, count in [('Industry', 175), ('Research', 160), ('Labs', 1)]:
                for index in range(count):
                    conn.execute(
                        """INSERT INTO headlines (url, run_id, date, captured_at, headline, desk, source_name)
                        VALUES (?, 'r', '2026-11-03', '2026-11-03T12:00:00Z', ?, ?, ?)""",
                        ("https://x.test/%s/%03d" % (desk, index), "Story %d" % index, desk, desk),
                    )
        original = store.dashboard_data()
        with TemporaryDirectory() as path:
            out = build_site(store, Path(__file__).resolve().parent.parent / 'site',
                             Path(path) / 'dist', repository='owner/repo', now=FIXED_NOW)
            base = json.loads((out / 'data.json').read_text())
            extra = json.loads((out / 'wire-more.json').read_text())
        self.assertEqual({k: base[k] for k in original}, original)
        self.assertEqual(len(base['headlines']), 2 * HEADLINES_PER_DESK + 1)
        self.assertEqual(len(extra['headlines']), 35)
        self.assertEqual(extra['schema_version'], 2)
        self.assertEqual(extra['base_count'], len(base['headlines']))
        self.assertEqual(extra['total_count'], 336)
        for key in ['generated_at', 'latest_run_id', 'repository']:
            self.assertEqual(extra[key], base[key])
        base_urls = {r['url'] for r in base['headlines']}
        extra_urls = {r['url'] for r in extra['headlines']}
        self.assertFalse(base_urls & extra_urls)
        self.assertEqual(len(base_urls | extra_urls), 336)
        self.assertEqual(store.dashboard_data(), original)

    def test_empty_store_has_a_valid_empty_supplement(self):
        store = temp_store(self)
        with TemporaryDirectory() as path:
            out = build_site(store, Path(__file__).resolve().parent.parent / 'site',
                             Path(path) / 'dist', now=FIXED_NOW)
            extra = json.loads((out / 'wire-more.json').read_text())
        self.assertEqual((extra['base_count'], extra['total_count'], extra['headlines']), (0, 0, []))


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class FullWireLogic(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_supplement_schema_matches_python_publisher(self):
        self.check("assert.equal(WIRE_SUPPLEMENT_VERSION, %d)" % WIRE_SUPPLEMENT_VERSION)

    def test_merge_preserves_exact_url_identity_and_order(self):
        self.check("""
            const row=(url,date,desk="Industry")=>({url,date,desk,headline:"Same title",published_at:"",captured_at:"2026-11-04T12:00:00Z",source_name:"Example"});
            const base=normalizeHeadlines([row("https://x.test/current","2026-11-04")]);
            const meta={generatedAt:"2026-11-04T12:00:00Z",latestRunId:"run",repository:"owner/repo"};
            const payload={schema_version:1,generated_at:meta.generatedAt,latest_run_id:"run",repository:"owner/repo",base_count:1,total_count:3,
                headlines:[row("https://x.test/older","2026-11-02"),row("https://other.test/story","2026-11-03","Research")]};
            const full=mergeWireSupplement(payload,base,meta);
            assert.deepEqual(full.map(x=>x.url),["https://x.test/current","https://other.test/story","https://x.test/older"]);
            assert.equal(base.length,1);
            assert.equal(full[1].desk,"Research");
            assert.equal(full[0].headline,full[1].headline);
        """)

    def test_invalid_supplement_is_rejected_without_mutating_base(self):
        self.check("""
            const base=normalizeHeadlines([{url:"https://x.test/base",headline:"Base",desk:"Industry"}]);
            const meta={generatedAt:"2026-11-04T12:00:00Z",latestRunId:"run",repository:"owner/repo"};
            const row={url:"https://x.test/older",headline:"Older",desk:"Industry"};
            const good={schema_version:1,generated_at:meta.generatedAt,latest_run_id:"run",repository:"owner/repo",base_count:1,total_count:2,headlines:[row]};
            for(const bad of [{...good,schema_version:2},{...good,generated_at:"2026-11-04T11:59:59Z"},
              {...good,latest_run_id:"other"},{...good,repository:"different/repo"},{...good,base_count:2},
              {...good,total_count:3},{...good,headlines:[null]},{...good,headlines:[{...row,url:"javascript:alert(1)"}]},
              {...good,headlines:[{...row,url:base[0].url}]},{...good,headlines:[{}]},
              {...good,total_count:3,headlines:[row,row]},{...good,headlines:[{...row,headline:{}}]}]) {
              assert.throws(()=>mergeWireSupplement(bad,base,meta),/wire|snapshot/i);
            }
            assert.equal(base.length,1);
            assert.deepEqual(mergeWireSupplement({...good,total_count:1,headlines:[]},base,meta),base);
        """)

    def test_full_wire_fetch_is_opt_in_and_recovers_from_http_error(self):
        self.check("""
            const meta={generatedAt:"2026-11-04T12:00:00Z",latestRunId:"run",repository:"owner/repo"};
            const controller=new AbortController();
            let hits=0;
            global.fetch=async(url,options)=>{hits++;assert.ok(url.startsWith("wire-more.json?"));assert.equal(options.cache,"no-store");assert.equal(options.signal,controller.signal);return {ok:false,status:404}};
            (async()=>{assert.equal(hits,0);await assert.rejects(loadWireSupplement([],meta,controller.signal),/404/);assert.equal(hits,1)})().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_cancelled_response_cannot_activate_full_wire(self):
        self.check("""
            const elements={wireScope:{},wireScopeNote:{}};
            document.getElementById=id=>elements[id];
            renderWireOptions=renderDesks=()=>{};
            state.meta={generatedAt:"2026-11-04T12:00:00Z",latestRunId:"run",repository:"owner/repo"};
            state.headlines=normalizeHeadlines([{url:"https://x.test/base",headline:"Base",desk:"Industry"}]);
            let resolve, signal;
            global.fetch=async(url,opts)=>{signal=opts.signal;return await new Promise(r=>resolve=r)};
            (async()=>{
              const job=expandWire();
              assert.equal(elements.wireScope.textContent,"Cancel loading");
              useLatestWire();
              assert.ok(signal.aborted);
              resolve({ok:true,json:async()=>({schema_version:1,generated_at:state.meta.generatedAt,latest_run_id:"run",
                repository:"owner/repo",base_count:1,total_count:2,headlines:[{url:"https://x.test/older",headline:"Older",desk:"Industry"}]})});
              await job;
              assert.equal(state.wireFull,false);
              assert.equal(state.wireAll,null);
              assert.equal(wireHeadlines().length,1);
              assert.match(elements.wireScope.textContent,/Load all/);
            })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_cached_full_scope_does_not_replace_base_or_redownload(self):
        self.check("""
            const elements={wireScope:{},wireScopeNote:{}};
            document.getElementById=id=>elements[id];
            renderWireOptions=renderDesks=()=>{};
            state.meta={generatedAt:"2026-11-04T12:00:00Z",latestRunId:"run",repository:"owner/repo"};
            state.headlines=normalizeHeadlines([{url:"https://x.test/base",headline:"Base",desk:"Industry"}]);
            const base=state.headlines;
            let calls=0;
            global.fetch=async()=>{calls++;return {ok:true,json:async()=>({schema_version:1,generated_at:state.meta.generatedAt,
              latest_run_id:"run",repository:"owner/repo",base_count:1,total_count:2,headlines:[{url:"https://x.test/older",headline:"Older",desk:"Industry"}]})}};
            (async()=>{
              await expandWire();
              assert.equal(wireHeadlines().length,2);
              assert.equal(state.headlines,base);
              useLatestWire();
              assert.equal(wireHeadlines(),base);
              await expandWire();
              assert.equal(calls,1);
              assert.equal(wireHeadlines().length,2);
            })().catch(e=>{console.error(e);process.exitCode=1});
        """)

    def test_missing_full_wire_keeps_latest_and_allows_retry(self):
        self.check("""
            const elements={wireScope:{},wireScopeNote:{}};
            document.getElementById=id=>elements[id];
            renderWireOptions=renderDesks=()=>{};
            state.meta={generatedAt:"2026-11-04T12:00:00Z",latestRunId:"run",repository:"owner/repo"};
            const base=state.headlines=normalizeHeadlines([{url:"https://x.test/base",headline:"Base",desk:"Industry"}]);
            global.fetch=async()=>({ok:false,status:404});
            (async()=>{
              await expandWire();
              assert.equal(wireController,null);
              assert.equal(wireHeadlines(),base);
              assert.match(elements.wireScopeNote.textContent,/Latest headlines are still available/);
              global.fetch=async()=>({ok:true,json:async()=>({schema_version:1,generated_at:state.meta.generatedAt,
                latest_run_id:"run",repository:"owner/repo",base_count:1,total_count:1,headlines:[]})});
              await expandWire();
              assert.equal(state.wireFull,true);
              assert.equal(wireHeadlines().length,1);
            })().catch(e=>{console.error(e);process.exitCode=1});
        """)
