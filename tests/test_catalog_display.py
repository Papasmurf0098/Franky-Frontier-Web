"""Historical catalog wording is clarified at display time without changing history."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class CatalogDisplay(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_old_openrouter_title_and_cost_signal_are_scoped_to_capture(self):
        self.check("""
            const item={headline:"Demo is free on OpenRouter",sourceName:"OpenRouter: Free models",
              sourceUrl:"https://openrouter.ai/a/demo:free",summary:"Source summary",
              notes:"Flags: hosted_api. Free to call, but calling it needs an OpenRouter account",
              score:4,priority:"High",breakdown:{}};
            const before=JSON.stringify(item);
            assert.equal(displayHeadline(item),"Demo · OpenRouter $0 token rates at capture");
            assert.match(displayCostText(item.notes,item),/recheck current pricing and availability/);
            assert.match(displayCostText(item.notes,item),/paid add-ons or fallbacks may charge/);
            assert.doesNotMatch(displayCostText(item.notes,item),/Free to call/);
            assert.match(storyTitle(item),/token rates at capture/);
            assert.match(cardHtml(item),/paid add-ons or fallbacks may charge/);
            assert.equal(JSON.stringify(item),before);
            assert.equal(displayHeadline({...item,sourceName:"Independent News"}),item.headline);
            assert.equal(displayHeadline({...item,sourceUrl:"https://example.test/"}),item.headline);
        """)

    def test_new_price_note_keeps_metadata_and_rechecks_current_pricing(self):
        self.check("""
            const item={sourceName:"OpenRouter: Free models",url:"https://openrouter.ai/a/demo:free",
              headline:"Demo is free on OpenRouter",
              signal:"Listed at $0 text pricing; calling it needs an OpenRouter account; rate limits apply, and paid add-ons or fallbacks may charge; listed context: 65,536 tokens"};
            const text=displayCostText(item.signal,item);
            assert.match(text,/At capture/);
            assert.match(text,/recheck current pricing and availability/);
            assert.match(text,/65,536 tokens/);
            assert.match(wireTitle(item),/token rates at capture/);
            assert.equal(displayCostText(item.signal,{...item,sourceName:"Other"}),item.signal);
        """)

    def test_legacy_open_model_wording_is_neutralized_without_changing_license_tag(self):
        self.check("""
            const item={headline:"a/example",sourceName:"Hugging Face: Trending models",url:"https://huggingface.co/a/example",
              summary:"Trending open model on Hugging Face, license other."};
            assert.equal(displaySummary(item),"Trending model on Hugging Face, license other.");
            assert.match(deskItem(item,true),/Trending model on Hugging Face/);
            assert.doesNotMatch(deskItem(item,true),/Trending open model/);
            state.filters.search="open";
            assert.ok(!matchesSearch(item));
            state.filters.search="hugging face";
            assert.ok(matchesSearch(item));
            assert.equal(displaySummary({...item,sourceName:"News"}),item.summary);
            assert.equal(displaySummary({...item,url:"https://example.test/"}),item.summary);
            assert.equal(displaySummary({...item,summary:"Trending GGUF model on Hugging Face, license mit."}),
              "Trending GGUF model on Hugging Face, license mit.");
            assert.equal(item.summary,"Trending open model on Hugging Face, license other.");
        """)
