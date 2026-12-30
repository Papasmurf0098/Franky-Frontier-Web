"""Read explicit bounded feed categories, never infer access from titles or routes."""
import unittest
from datetime import timedelta
from pathlib import Path
from franky.parsing import parse_feed
from franky.scoring import assess
from franky.scanner import load_sources, run_scan
from franky.fetcher import FetchResult
from .helpers import FIXED_NOW,FIXED_TODAY,temp_store

ROOT=Path(__file__).resolve().parents[1]
SOURCE=next(s for s in load_sources(ROOT/"config"/"sources.json") if s["name"]=="OpenAI News")
BASE="https://openai.com/business/learn/"
DESC="Build free creator workflows with local models and automation for small business."
TITLE="A free creator workflow app you can run locally"

def rss_item(slug,title,category):
    return f"<item><title>{title}</title><link>{BASE}{slug}</link><pubDate>Tue, 03 Nov 2026 10:00:00 GMT</pubDate><description>{DESC}</description>{category}</item>"

def rss(*items):
    return "<rss version='2.0'><channel>" + "".join(items) + "</channel></rss>"

def item(slug,category):
    return {"url":BASE+slug,"title":TITLE,"description":DESC,"published":FIXED_TODAY.isoformat(),"published_source":"feed:entry","status":"new","feed_category":category}

class PublisherLearningFormat(unittest.TestCase):
    def test_direct_single_category_only_bounded_and_not_nested(self):
        entries=parse_feed(rss(
            rss_item("webinar","A webinar","<category>Webinars</category>"),
            rss_item("duplicate","Same","<category>Guides</category><category>Guides</category>"),
            rss_item("conflict","Conflicting","<category>Webinars</category><category>Demos</category>"),
            rss_item("markup","Nested","<category><b>Webinars</b></category>"),
            rss_item("long","Long","<category>"+"x"*65+"</category>"),
            rss_item("foreign","Foreign namespace","<other:category xmlns:other='urn:alt'>Webinars</other:category>"),
            rss_item("blank","Blank","<category> </category>"),
            rss_item("absent","Absent","")
        ),SOURCE["url"],20,FIXED_TODAY)
        by={row["link"].rsplit("/",1)[1]:row for row in entries}
        self.assertEqual(by["webinar"].get("feed_category"),"Webinars")
        self.assertEqual(by["duplicate"].get("feed_category"),"Guides")
        for key in ("conflict","markup","long","foreign","blank","absent"):
            self.assertFalse(by[key].get("feed_category"),key)
        atom="""<feed xmlns="http://www.w3.org/2005/Atom">
          <entry><title>Tool</title><link href="https://openai.com/business/learn/demo"/><category term="Demos"/></entry>
        </feed>"""
        self.assertEqual(parse_feed(atom,SOURCE["url"])[0].get("feed_category"),"Demos")

    def test_scoring_respects_exact_publisher_format_without_demoting_demo_or_guide(self):
        webinar=assess(item("webinar","Webinars"),SOURCE,[],FIXED_TODAY)
        demo=assess(item("demo","Demos"),SOURCE,[],FIXED_TODAY)
        guide=assess(item("guide","Guides"),SOURCE,[],FIXED_TODAY)
        unknown=assess(item("other",""),SOURCE,[],FIXED_TODAY)
        self.assertEqual(webinar["priority"],"Medium")
        self.assertFalse(webinar["usable"]);self.assertFalse(webinar["on_device"])
        self.assertEqual(webinar["breakdown"]["practicality"],0)
        self.assertIn("publisher_webinar",webinar["flags"])
        self.assertIn("webinar",webinar["at_home_use"])
        self.assertIn("publisher_demo",demo["flags"])
        self.assertIn("demonstration",demo["at_home_use"])
        self.assertIn("publisher_guide",guide["flags"])
        for result in (demo,guide):
            self.assertEqual(result["priority"],unknown["priority"])
            self.assertEqual(result["score"],unknown["score"])
            self.assertEqual(result["usable"],unknown["usable"])
        self.assertNotIn("publisher_webinar",unknown["flags"])
        for candidate in [dict(item("webinar","Webinars"),url="https://other.test/business/learn/webinar"),
                          dict(item("webinar","Webinars"),url="https://openai.com/index/webinar"),
                          dict(item("webinar","Webinars"),url="https://user:password@openai.com/business/learn/webinar"),
                          item("webinar","A webinar"),
                          item("webinar","Webinars, Demos")]:
            self.assertNotIn("publisher_webinar",assess(candidate,SOURCE,[],FIXED_TODAY)["flags"])
        self.assertNotIn("publisher_webinar",assess(item("webinar","Webinars"),dict(SOURCE,name="Other publisher"),[],FIXED_TODAY)["flags"])

    def test_pipeline_wire_preserved_and_category_only_edit_is_not_new_news(self):
        source=dict(SOURCE,read_articles=False);store=temp_store(self)
        class Replay:
            def __init__(self):self.calls=[];self.category="Webinars"
            def get(self,url,**kw):
                self.calls.append(url)
                if url!=source["url"]:raise AssertionError("Unexpected request")
                return FetchResult(url,url,200,rss(rss_item("webinar","A free creator workflow app",f"<category>{self.category}</category>"),
                   rss_item("demo","Introducing downloadable personal models","<category>Demos</category>"),
                   rss_item("guide","A step-by-step automation tutorial","<category>Guides</category>")))
        fetch=Replay()
        first=run_scan(store,[source],fetcher=fetch,now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(first["headlines"],3)
        with store.reader() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM headlines").fetchone()[0],3)
            wire={r["url"]:r["signal"] for r in conn.execute("SELECT url,signal FROM headlines")}
            self.assertIn("Publisher RSS format: webinar",wire[BASE+"webinar"])
            self.assertIn("Publisher RSS format: demonstration",wire[BASE+"demo"])
            self.assertIn("Publisher RSS format: guide",wire[BASE+"guide"])
            rows={r["source_url"]:dict(r) for r in conn.execute("SELECT source_url,priority,notes FROM findings")}
            self.assertEqual(rows[BASE+"webinar"]["priority"],"Medium")
            self.assertIn("publisher_webinar",rows[BASE+"webinar"]["notes"])
            self.assertIn("publisher_demo",rows[BASE+"demo"]["notes"])
            self.assertIn("publisher_guide",rows[BASE+"guide"]["notes"])
        fetch.category="Demos"
        repeat=run_scan(store,[source],fetcher=fetch,now=FIXED_NOW+timedelta(days=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual((repeat["headlines"],repeat["findings"],repeat["updated"]),(0,0,0))
        self.assertEqual(fetch.calls,[SOURCE["url"],SOURCE["url"]])
