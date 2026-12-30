"""Targeted public MLX catalog leads keep exact metadata and avoid invented support."""
import json
import unittest
from datetime import timedelta
from pathlib import Path
from franky.adapters import hugging_face_models
from franky.scanner import load_sources, run_scan
from .helpers import FIXED_NOW, FIXED_TODAY, FakeSite, quick_fetcher, temp_store

REPO=Path(__file__).resolve().parent.parent


def fixture():
    return [
        {"id":"synthetic/audio-alpha","tags":["mlx","license:mit"],"createdAt":"2026-11-03T10:00:00Z","likes":101,"pipeline_tag":"text-to-speech"},
        {"id":"synthetic/chat-beta","library_name":"mlx","tags":[],"createdAt":"2026-11-03T11:00:00Z","likes":60,"gated":"manual"},
        {"id":"synthetic/not-mlx","tags":["mlx-ish"],"createdAt":"2026-11-03T10:00:00Z"},
        {"id":"synthetic/private","tags":["mlx"],"private":True},
        {"id":"synthetic/disabled","tags":["mlx"],"disabled":True}
    ]


class MLXModelSource(unittest.TestCase):
    def test_tag_or_library_verified_in_payload_and_no_compatibility_claim(self):
        from franky.adapters import hugging_face_mlx_models
        raw=fixture()
        rows=hugging_face_mlx_models(raw)
        self.assertEqual([x["title"] for x in rows],["synthetic/audio-alpha","synthetic/chat-beta"])
        self.assertEqual(rows[0]["link"],"https://huggingface.co/synthetic/audio-alpha")
        self.assertEqual(rows[0]["published_at"],"2026-11-03T10:00:00Z")
        self.assertIn("MLX catalog",rows[0]["summary"])
        self.assertIn("license mit",rows[0]["summary"])
        self.assertIn("text-to-speech",rows[0]["signal"])
        self.assertIn("gated access (manual approval)",rows[1]["signal"])
        self.assertTrue(all("not verified compatibility" in x["signal"] for x in rows))
        self.assertNotIn("runs on your laptop",rows[0]["summary"])
        # The separate adapter must not rewrite existing generic model identities.
        generic=hugging_face_models(raw[:2])
        self.assertNotIn("MLX catalog",generic[0]["summary"])
        self.assertEqual(rows[0]["title"],generic[0]["title"])

    def test_source_is_exact_bounded_account_free(self):
        sources=load_sources(REPO/"config"/"sources.json")
        chosen=[x for x in sources if x["name"]=="Hugging Face: Trending MLX"]
        self.assertEqual(len(chosen),1)
        source=chosen[0]
        self.assertEqual(source["url"],"https://huggingface.co/api/models?filter=mlx&sort=trendingScore&direction=-1&limit=20")
        self.assertEqual((source["adapter"],source["trust_tier"],source["cadence_hours"],source["max_items"]),("hugging_face_mlx_models","Tier 3",24,8))
        self.assertEqual(source["desk"],"Releases")
        self.assertIn("compatibility",source["caution"])
        self.assertNotIn("headers",source)

    def test_pipeline_uses_only_explicit_public_mlx_and_replays_cleanly(self):
        sources=load_sources(REPO/"config"/"sources.json")
        source=next(x for x in sources if x["name"]=="Hugging Face: Trending MLX")
        store=temp_store(self)
        site=FakeSite({"/robots.txt":(200,"User-agent: *\nAllow: /\n",{"Content-Type":"text/plain"})})
        self.addCleanup(site.close)
        site.routes["/api"]=(200,json.dumps(fixture()),{"Content-Type":"application/json"})
        local=dict(source,url=site.base+"/api")
        first=run_scan(store,[local],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(first["headlines"],2)
        with store.reader() as conn:
            self.assertEqual({r["url"] for r in conn.execute("SELECT url FROM headlines")},
                             {"https://huggingface.co/synthetic/audio-alpha","https://huggingface.co/synthetic/chat-beta"})
            self.assertTrue(all(r["outcome"]=="stored" for r in conn.execute("SELECT outcome FROM seen_items")))
        again=run_scan(store,[local],fetcher=quick_fetcher(),now=FIXED_NOW+timedelta(days=1,minutes=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual((again["headlines"],again["findings"],again["updated"]),(0,0,0))

    def test_conflict_and_explicit_gate_match_generic_catalog_when_integrated(self):
        from franky.adapters import hugging_face_mlx_models
        raw=[
            {"id":"synthetic/one","tags":["mlx","license:mit","license:apache-2.0"],"gated":False},
            {"id":"synthetic/two","tags":["mlx","license:mit","license:mit"],"gated":"manual"},
            {"id":"synthetic/three","tags":["mlx"]},
        ]
        rows=hugging_face_mlx_models(raw)
        self.assertEqual(rows[0]["summary"],"Trending MLX catalog model on Hugging Face.")
        self.assertEqual(rows[0]["signal"].count("conflicting license tags"),1)
        self.assertEqual(rows[0]["signal"].count("access gate: explicitly not gated"),1)
        self.assertIn("license mit",rows[1]["summary"])
        self.assertEqual(rows[1]["signal"].count("gated access (manual approval)"),1)
        self.assertNotIn("access gate:",rows[2]["signal"])
