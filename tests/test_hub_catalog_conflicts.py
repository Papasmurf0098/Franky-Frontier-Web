"""Conservative handling of contradictory model metadata in public listings."""
import unittest
from franky.adapters import hugging_face_models


class HubCatalogConflicts(unittest.TestCase):
    def test_conflicting_license_tags_are_order_independent_and_not_selected(self):
        tags=[
          ["license:mit","license:apache-2.0"],
          ["license:apache-2.0","license:mit"],
          ["license:mit","license:mit"],
          ["license:mit","license:invalid; prose"],
          ["license:invalid; prose"],
        ]
        rows=hugging_face_models([{"id":"org/model-"+str(i),"tags":v} for i,v in enumerate(tags)])
        for i in (0,1,3):
            self.assertEqual(rows[i]["summary"],"Trending model on Hugging Face.")
            self.assertIn("conflicting license tags",rows[i]["signal"])
        self.assertEqual(rows[2]["summary"],"Trending model on Hugging Face, license mit.")
        self.assertNotIn("conflicting license tags",rows[2]["signal"])
        self.assertNotIn("conflicting license tags",rows[4]["signal"])

    def test_explicit_false_gate_is_distinct_from_missing_or_invalid(self):
        rows=hugging_face_models([
          {"id":"org/model-false","gated":False},
          {"id":"org/model-missing"},
          {"id":"org/model-zero","gated":0},
          {"id":"org/model-string","gated":"false"},
          {"id":"org/model-auto","gated":"auto"},
        ])
        self.assertIn("access gate: explicitly not gated",rows[0]["signal"])
        for row in rows[1:4]:
            self.assertNotIn("access gate:",row["signal"])
            self.assertNotIn("gated access",row["signal"])
        self.assertIn("gated access (automatic approval mode)",rows[4]["signal"])

    def test_conflicting_repository_id_aliases_do_not_choose_one(self):
        rows=hugging_face_models([
            {"id":"org/a","modelId":"org/b"},
            {"id":"org/a","modelId":"org/a"},
            {"modelId":"org/b"},
            {"id":"org/c","modelId":""},
        ])
        self.assertEqual([row["title"] for row in rows],["org/a","org/b","org/c"])
