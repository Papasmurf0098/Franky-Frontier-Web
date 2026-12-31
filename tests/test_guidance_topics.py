"""Generated topic leads are not verified product capabilities."""
import unittest
from franky.scoring import assess
from .helpers import FIXED_TODAY, source_for


class GuidanceTopics(unittest.TestCase):
    def score(self, title, description="", text=""):
        item = {"title": title, "description": description, "text": text,
                "published": "2026-11-03", "published_source": "feed:entry",
                "url": "https://a.test/story", "status": "new"}
        return assess(item, source_for("https://a.test/feed"), [], FIXED_TODAY)

    def test_theme_does_not_promise_tool(self):
        for title, topic in [
            ("A recap of video news", "image or video"),
            ("A security honeypot for AI agents", "automation or agent"),
            ("Speech recognition policy debate", "voice or audio"),
            ("A developer API discussion", "coding"),
            ("Document research roundup", "research"),
        ]:
            with self.subTest(title=title):
                guidance = self.score(title)["at_home_use"]
                self.assertIn(topic, guidance)
                self.assertIn("topic lead", guidance.lower())
                self.assertIn("verify", guidance.lower())

    def test_separate_body_only_signal_and_multiple_topics(self):
        body = self.score("A monthly roundup", text="The article mentions video.")
        self.assertIn("article text", body["at_home_use"])
        mixed = self.score("Speech synthesis, image generation and agent workflows")
        self.assertIn("multiple topic", mixed["at_home_use"].lower())
        self.assertIn("verify", mixed["at_home_use"].lower())

    def test_generic_usable_and_corporate_context_are_qualified(self):
        self.assertIn("verify", self.score("A new app now available")["at_home_use"].lower())
        result = self.score("Company acquisition of an agent startup")
        self.assertEqual(result["priority"], "Low")
        self.assertIn("context", result["at_home_use"].lower())
        self.assertIn("not", result["at_home_use"].lower())

    def test_stronger_access_and_local_evidence_take_precedence(self):
        self.assertIn("availability", self.score("Speech model", "Join the waitlist")["at_home_use"])
        self.assertIn("requirements", self.score("Speech model", "Runs locally on a laptop using GGUF")["at_home_use"])
