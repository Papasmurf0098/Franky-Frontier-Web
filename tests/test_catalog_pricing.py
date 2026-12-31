"""Catalog metadata never implies zero-cost inference or unrestricted model access."""
import unittest
from franky import adapters


class CatalogPricing(unittest.TestCase):
    def model(self, pricing, **fields):
        return {"id": "a/demo:free", "name": "Demo (free)", "description": "Source description.",
                "created": 1793000000, "pricing": pricing, **fields}

    def test_paid_or_indeterminate_text_components_are_not_free(self):
        base = {"prompt": "0", "completion": "0"}
        prices = [
            {**base, "request": "0.01"},
            {**base, "internal_reasoning": "0.00001"},
            {**base, "input_cache_read": "0.00001"},
            {**base, "input_cache_write": "0.00001"},
            {**base, "request": "-1"},
            {**base, "request": None},
            {**base, "request": False},
            {**base, "prompt": False},
            {**base, "completion": "1e-1000"},
            {**base, "prompt": "NaN"},
            {"prompt": "0"},
            {"completion": "0"},
        ]
        for pricing in prices:
            with self.subTest(pricing=pricing):
                self.assertEqual(adapters.openrouter_free_models({"data": [self.model(pricing)]}), [])

    def test_conditional_text_pricing_is_not_unconditionally_free(self):
        base = {"prompt": "0", "completion": "0"}
        for override in [
            [{"min_prompt_tokens": 200_000, "prompt": "0.0001"}],
            [{"utc_start": 900, "utc_end": 1700, "request": "0.01"}],
            [{"min_unit_index": 100, "internal_reasoning": "0.01"}],
            [{"input_cache_write": None}],
            [None], "unexpected", None,
        ]:
            with self.subTest(override=override):
                self.assertEqual(adapters.openrouter_free_models({"data": [self.model({**base, "overrides": override})]}), [])

    def test_valid_zero_text_rates_keep_original_identity_and_qualify_cost(self):
        model = self.model({"prompt": "0.000", "completion": "0E-10", "request": "0",
                            "image": "0.01", "web_search": "0.02",
                            "overrides": [{"min_prompt_tokens": 1000, "completion": "0"}]})
        entry = adapters.openrouter_free_models({"data": [model]})[0]
        self.assertEqual(entry["title"], "Demo is free on OpenRouter")
        self.assertEqual(entry["summary"], "Source description.")
        self.assertEqual(entry["link"], "https://openrouter.ai/a/demo:free")
        self.assertIn("text pricing", entry["signal"])
        self.assertIn("needs an OpenRouter account", entry["signal"])
        self.assertIn("rate limits", entry["signal"])
        self.assertIn("paid add-ons", entry["signal"])
        self.assertIn("fallbacks", entry["signal"])


    def test_explicit_nontext_catalog_models_are_not_presented_as_free_text(self):
        base = {"prompt": "0", "completion": "0", "image": "0.02"}
        for architecture in [
            {"input_modalities": ["text"], "output_modalities": ["image"]},
            {"input_modalities": ["audio"], "output_modalities": ["text"]},
            {"input_modalities": ["text"], "output_modalities": "text"},
        ]:
            self.assertEqual(adapters.openrouter_free_models({"data": [self.model(base, architecture=architecture)]}), [])
        model = self.model(base, architecture={"input_modalities": ["text", "image"], "output_modalities": ["text"]},
                           context_length=65536, top_provider={"max_completion_tokens": 4096})
        entry = adapters.openrouter_free_models({"data": [model]})[0]
        self.assertIn("listed context: 65,536 tokens", entry["signal"])
        self.assertIn("top-provider completion ceiling: 4,096 tokens", entry["signal"])
        self.assertIn("share the context window", entry["signal"])
        self.assertEqual(entry["summary"], "Source description.")


class HubMetadata(unittest.TestCase):
    def test_missing_format_does_not_invent_open_access(self):
        for tags in ([], None, "gguf", ["license:other"]):
            entry = adapters.hugging_face_models([{"id": "a/example", "tags": tags}])[0]
            self.assertNotIn("open model", entry["summary"])
            self.assertNotIn("GGUF", entry["summary"])

    def test_task_library_and_explicit_gate_are_cautious_metadata_not_new_headline(self):
        model = {"id": "a/demo-GGUF", "tags": ["gguf", "license:mit"], "likes": 10,
                 "downloads": 20, "pipeline_tag": "text-to-speech", "library_name": "mlx", "gated": "manual"}
        entry = adapters.hugging_face_models([model])[0]
        self.assertEqual(entry["title"], model["id"])
        self.assertEqual(entry["summary"], "Trending GGUF model on Hugging Face, license mit.")
        self.assertIn("task tag: text-to-speech", entry["signal"])
        self.assertIn("library tag: mlx", entry["signal"])
        self.assertIn("gated access (manual approval)", entry["signal"])
        self.assertNotIn("runs on", entry["signal"])

    def test_missing_and_malformed_metadata_are_not_claimed(self):
        entry = adapters.hugging_face_models([{"id": "a/demo", "tags": [], "pipeline_tag": {"x": 1},
                                               "library_name": "<script>", "gated": "maybe"}])[0]
        self.assertNotIn("task tag", entry["signal"])
        self.assertNotIn("library tag", entry["signal"])
        self.assertNotIn("gated access", entry["signal"])

    def test_private_and_disabled_rows_are_not_offered(self):
        items = [{"id": "a/private", "private": True}, {"id": "a/disabled", "disabled": True},
                 {"id": "a/public", "private": False, "disabled": False}]
        self.assertEqual([row["title"] for row in adapters.hugging_face_models(items)], ["a/public"])

class CatalogTimeAndCounts(unittest.TestCase):
    def test_openrouter_keeps_exact_catalog_timestamp_and_sorts_within_day(self):
        from datetime import datetime, timezone
        midnight = int(datetime(2026, 12, 30, tzinfo=timezone.utc).timestamp())
        rows = [{"id": "a/" + name, "name": name, "created": midnight + seconds,
                 "pricing": {"prompt": "0", "completion": "0"}}
                for name, seconds in [("early", 10), ("late", 50000), ("middle", 25000)]]
        rows.append({"id": "a/unknown", "name": "unknown", "created": None,
                     "pricing": {"prompt": "0", "completion": "0"}})
        entries = adapters.openrouter_free_models({"data": rows})
        self.assertEqual([entry["link"] for entry in entries],
                         ["https://openrouter.ai/a/late", "https://openrouter.ai/a/middle",
                          "https://openrouter.ai/a/early", "https://openrouter.ai/a/unknown"])
        self.assertEqual(entries[0]["published"], "2026-12-30")
        self.assertEqual(entries[0]["published_at"], "2026-12-30T13:53:20Z")
        self.assertEqual(entries[-1]["published_at"], "")

    def test_nonfinite_counts_cannot_discard_the_whole_api_response(self):
        hits = [{"objectID": "1", "title": "A local tool", "points": float("nan"),
                 "num_comments": float("inf")},
                {"objectID": "2", "title": "Another tool", "points": 120, "num_comments": 4}]
        rows = adapters.hacker_news({"hits": hits})
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["signal"], "0 points and 0 comments on Hacker News")
        self.assertEqual(rows[1]["signal"], "120 points and 4 comments on Hacker News")
        model = adapters.hugging_face_models([{"id": "a/demo", "likes": float("inf"), "downloads": float("nan")}])[0]
        self.assertEqual(model["signal"], "0 likes and 0 downloads on Hugging Face")
        orow = adapters.openrouter_free_models({"data": [{"id": "a/demo", "created": float("nan"),
                    "pricing": {"prompt": "0", "completion": "0"}}]})[0]
        self.assertEqual(orow["published_at"], "")

class CatalogPipeline(unittest.TestCase):
    def test_openrouter_cap_keeps_newest_eligible_exact_times_and_replay_is_quiet(self):
        import json
        from datetime import timedelta
        from .helpers import FIXED_NOW, FakeSite, source_for, temp_store, quick_fetcher
        from franky.scanner import run_scan
        store = temp_store(self)
        site = FakeSite({"/robots.txt": "User-agent: *\nAllow: /\n"})
        self.addCleanup(site.close)
        models = [
            {"id": "a/" + name, "name": name, "description": "A local test agent.",
             "created": int((FIXED_NOW - timedelta(minutes=mins)).timestamp()), "pricing": price}
            for name, mins, price in [
                ("early", 180, {"prompt": "0", "completion": "0"}),
                ("late", 5, {"prompt": "0", "completion": "0"}),
                ("middle", 60, {"prompt": "0", "completion": "0"}),
                ("paid", 1, {"prompt": "0", "completion": "0", "request": "0.01"}),
            ]
        ]
        site.routes["/models"] = (200, json.dumps({"data": models}), {"Content-Type": "application/json"})
        source = source_for(site.base + "/models", kind="api", adapter="openrouter_free_models",
                            max_items=2, cadence_hours=1, wire_only=True)
        first = run_scan(store, [source], fetcher=quick_fetcher(), now=FIXED_NOW, today=FIXED_NOW.date())
        self.assertEqual(first["sources"][0]["status"], "ok")
        self.assertEqual(first["headlines"], 2)
        with store.reader() as conn:
            rows = conn.execute("SELECT url,published_at FROM headlines ORDER BY published_at DESC").fetchall()
        self.assertEqual([tuple(row) for row in rows],
                         [("https://openrouter.ai/a/late", "2026-11-04T11:55:00Z"),
                          ("https://openrouter.ai/a/middle", "2026-11-04T11:00:00Z")])
        later = FIXED_NOW + timedelta(hours=2)
        second = run_scan(store, [source], fetcher=quick_fetcher(), now=later, today=later.date())
        self.assertEqual(second["sources"][0]["status"], "ok")
        self.assertEqual((second["headlines"], second["findings"], second["updated"]), (0, 0, 0))
        self.assertEqual(site.hits("/models"), 2)

    def test_hub_signal_metadata_and_attention_do_not_create_fake_updates(self):
        import json
        from datetime import timedelta
        from .helpers import FIXED_NOW, FakeSite, source_for, temp_store, quick_fetcher
        from franky.scanner import run_scan
        store = temp_store(self)
        site = FakeSite({"/robots.txt": "User-agent: *\nAllow: /\n"})
        self.addCleanup(site.close)
        row = {"id": "a/agent-GGUF", "tags": ["gguf", "license:mit"],
               "createdAt": "2026-11-04T10:00:00Z", "likes": 10}
        source = source_for(site.base + "/models", kind="api", adapter="hugging_face_models",
                            cadence_hours=1, wire_only=True)
        site.routes["/models"] = (200, json.dumps([row]), {"Content-Type": "application/json"})
        first = run_scan(store, [source], fetcher=quick_fetcher(), now=FIXED_NOW, today=FIXED_NOW.date())
        self.assertEqual(first["headlines"], 1)
        row.update(likes=100, pipeline_tag="text-generation", library_name="mlx", gated="auto")
        site.routes["/models"] = (200, json.dumps([row]), {"Content-Type": "application/json"})
        later = FIXED_NOW + timedelta(hours=2)
        second = run_scan(store, [source], fetcher=quick_fetcher(), now=later, today=later.date())
        self.assertEqual((second["headlines"], second["findings"], second["updated"]), (0, 0, 0))
        with store.reader() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM headlines").fetchone()[0], 1)
