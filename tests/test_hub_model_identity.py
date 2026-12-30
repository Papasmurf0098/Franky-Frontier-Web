"""Catalog records must be exact model repository IDs, not arbitrary URL paths."""
import unittest
from franky.adapters import hugging_face_models


class HubModelIdentity(unittest.TestCase):
    def test_invalid_repo_ids_cannot_displace_or_create_model_links(self):
        valid=["org/Model_1.2-GGUF","org-1/model_2","_org/model"]
        malformed=["org/model/extra","org/../model","org/model?query=1","org/model#frag",
                   "org/%2Fmodel","org/model.git","org/model--name","org/model..name",
                   "org/.model","org/model.","org/model-","org/","/model","org/model\n",
                   "org/"+"a"*97,"org/model\\other"]
        rows=[{"id":id,"tags":["gguf","license:mit"]} for id in malformed+valid]
        out=hugging_face_models(rows)
        self.assertEqual([x["title"] for x in out],valid)
        self.assertEqual([x["link"] for x in out],["https://huggingface.co/"+id for id in valid])
        self.assertTrue(all(x["summary"]=="Trending GGUF model on Hugging Face, license mit." for x in out))

    def test_bounded_license_token_never_creates_a_fake_tag(self):
        ids=["org/model-a","org/model-b","org/model-c","org/model-d"]
        tags=[["license:apache-2.0"],["license:other"],["license:mit; gated access (manual approval)"],["license:"+"a"*65]]
        out=hugging_face_models([{"id":id,"tags":tag} for id,tag in zip(ids,tags)])
        self.assertEqual(len(out),4)
        self.assertEqual(out[0]["summary"],"Trending model on Hugging Face, license apache-2.0.")
        self.assertEqual(out[1]["summary"],"Trending model on Hugging Face, license other.")
        self.assertEqual(out[2]["summary"],"Trending model on Hugging Face.")
        self.assertEqual(out[3]["summary"],"Trending model on Hugging Face.")
