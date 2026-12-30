"""Source names used as visible ownership keys must not be ambiguous."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from franky.scanner import load_sources,ConfigError
from .helpers import source_for


class SourceNames(unittest.TestCase):
    def validate(self,sources):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"sources.json"
            path.write_text(json.dumps({"sources":sources}))
            return load_sources(path)

    def test_distinct_urls_cannot_share_the_same_or_case_only_name(self):
        one=source_for("https://a.test/feed",name="Example AI")
        for name in ["Example AI","example ai","EXAMPLE AI"]:
            two=source_for("https://b.test/feed",name=name)
            with self.assertRaisesRegex(ConfigError,"duplicate source name"):
                self.validate([one,two])
        two=source_for("https://b.test/feed",name="Example Research")
        self.assertEqual(len(self.validate([one,two])),2)

    def test_names_are_nonempty_trimmed_strings_and_url_errors_still_win(self):
        one=source_for("https://a.test/feed",name="Example")
        for name in [" Example","Example ",42]:
            with self.assertRaisesRegex(ConfigError,"source name"):
                self.validate([source_for("https://b.test/feed",name=name)])
        with self.assertRaisesRegex(ConfigError,"duplicate source URL"):
            self.validate([one,dict(one)])
