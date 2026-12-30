"""Publisher-labeled customer examples are context, not directly usable releases."""
import unittest
from datetime import timedelta
from pathlib import Path
from franky.scoring import assess
from franky.scanner import load_sources, run_scan
from franky.fetcher import FetchResult
from .helpers import FIXED_NOW, FIXED_TODAY, temp_store, rss

BASE=Path(__file__).resolve().parents[1]
SOURCE=next(s for s in load_sources(BASE/"config"/"sources.json") if s["name"]=="OpenAI News")
STORY="https://openai.com/business/customer-stories/example-team"
RELEASE="https://openai.com/index/creator-workflow-tool"
TITLE="Free creator workflow app for small business automation"
DESCRIPTION="Build workflows for creators with an open source local model you can run on your laptop."

def item(url,**kw):
    return dict(title=TITLE,description=DESCRIPTION,text="",url=url,published=FIXED_TODAY.isoformat(),published_source="feed",status="new",**kw)

class PublisherCaseStudy(unittest.TestCase):
    def test_exact_customer_story_path_is_medium_context_no_local_or_practical_bonus(self):
        result=assess(item(STORY),SOURCE,[],FIXED_TODAY)
        direct=assess(item(RELEASE),SOURCE,[],FIXED_TODAY)
        self.assertEqual(direct["priority"],"High")
        self.assertEqual(result["priority"],"Medium")
        self.assertFalse(result["usable"]);self.assertFalse(result["on_device"])
        self.assertEqual(result["breakdown"]["practicality"],0)
        self.assertIn("publisher_case_study",result["flags"])
        self.assertIn("example",result["at_home_use"])
        self.assertIn("separately",result["at_home_use"])
        self.assertNotIn("publisher_case_study",direct["flags"])
        self.assertTrue(direct["on_device"])

    def test_source_identity_and_exact_article_path_only(self):
        for url in ["https://example.test/business/customer-stories/example-team",
                    "https://openai.com.evil.test/business/customer-stories/example-team",
                    "https://openai.com/business/customer-stories/",
                    "https://openai.com/business/learn/how-to-use-codex",
                    "https://openai.com/index/customer-stories-tool",
                    "https://openai.com/business/customer-stories/example-team/more",
                    "https://user:pass@openai.com/business/customer-stories/example-team"]:
            with self.subTest(url=url):
                result=assess(item(url),SOURCE,[],FIXED_TODAY)
                self.assertNotIn("publisher_case_study",result["flags"])
        self.assertNotIn("publisher_case_study",assess(item(STORY),dict(SOURCE,name="Another publisher"),[],FIXED_TODAY)["flags"])

    def test_case_study_and_release_both_on_wire_without_duplicate_or_false_high(self):
        source=dict(SOURCE,read_articles=False)
        when="Tue, 03 Nov 2026 10:00:00 GMT"
        xml=rss((TITLE,STORY,when,DESCRIPTION),("Introducing an open source downloadable personal assistant",RELEASE,when,DESCRIPTION))
        class Replay:
            def __init__(self): self.calls=[]
            def get(self,url,**kw):
                self.calls.append(url)
                if url!=source["url"]:raise AssertionError("Unexpected request")
                return FetchResult(url,url,200,xml)
        fetch=Replay();store=temp_store(self)
        first=run_scan(store,[source],fetcher=fetch,now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(first["headlines"],2)
        with store.reader() as conn:
            self.assertEqual({r[0] for r in conn.execute("SELECT url FROM headlines")},{STORY,RELEASE})
            rows={r["source_url"]:dict(r) for r in conn.execute("SELECT source_url,priority,notes,at_home_use FROM findings")}
            self.assertEqual(rows[STORY]["priority"],"Medium")
            self.assertIn("publisher_case_study",rows[STORY]["notes"])
            self.assertEqual(rows[RELEASE]["priority"],"High")
        repeat=run_scan(store,[source],fetcher=fetch,now=FIXED_NOW+timedelta(days=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual((repeat["headlines"],repeat["findings"],repeat["updated"]),(0,0,0))
        self.assertEqual(fetch.calls,[source["url"],source["url"]])
