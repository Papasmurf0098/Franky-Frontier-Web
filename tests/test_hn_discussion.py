"""Preserve exact captured HN discussion identity without changing story identity."""
import json
import shutil
import unittest
from datetime import timedelta

from franky import adapters
from franky.scanner import run_scan, _tidy_item
from . import test_dashboard_logic as dashboard
from .helpers import FIXED_NOW, FIXED_TODAY, FakeSite, quick_fetcher, source_for, temp_store
from .test_api_sources import hn_hit, JSON_HEADERS, ROBOTS_OK, api_source


class HNDiscussion(unittest.TestCase):
    def test_adapter_keeps_ascii_story_id_separate_from_signal(self):
        row=adapters.hacker_news({"hits":[hn_hit(objectID="12345")]})[0]
        self.assertEqual(row["discussion_id"],"12345")
        self.assertEqual(row["signal"],"120 points and 40 comments on Hacker News")
        self.assertEqual(row["link"],"https://example.test/tool")
        for bad in ["0","0123","１２３","123&other=1","1\n2","9"*21,None]:
            self.assertEqual(adapters.hacker_news({"hits":[hn_hit(objectID=bad)]}),[])
        item={"title":"Synthetic","signal":row["signal"],"discussion_id":"12345"}
        _tidy_item(item,FIXED_TODAY);_tidy_item(item,FIXED_TODAY)
        self.assertEqual(item["signal"],row["signal"]+"\nHN discussion ID: 12345")
        ask=adapters.hacker_news({"hits":[hn_hit(objectID="12345",url=None)]})[0]
        self.assertEqual(ask["link"],"https://news.ycombinator.com/item?id=12345")

    def test_scan_retains_exact_discussion_without_summary_or_replay_churn(self):
        store=temp_store(self)
        site=FakeSite(dict(ROBOTS_OK)); self.addCleanup(site.close)
        source=api_source(site.base+"/api",name="Hacker News: AI")
        def respond(**overrides):
            site.routes["/api"]=(200,json.dumps({"hits":[hn_hit(**overrides)]}),JSON_HEADERS)
        respond(objectID="12345",points=340)
        first=run_scan(store,[source],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual((first["headlines"],first["findings"]),(1,1))
        data=store.dashboard_data()
        headline=data["headlines"][0]; finding=data["findings"][0]
        self.assertEqual(headline["url"],"https://example.test/tool")
        self.assertEqual(finding["source_url"],headline["url"])
        self.assertEqual(headline["summary"],"")
        self.assertEqual(headline["signal"],"340 points and 40 comments on Hacker News\nHN discussion ID: 12345; posted: 2026-11-03T10:00:00Z")
        self.assertEqual(finding["summary"],"340 points and 40 comments on Hacker News.")
        self.assertTrue(finding["notes"].endswith("HN discussion ID: 12345; posted: 2026-11-03T10:00:00Z"))
        respond(objectID="67890",points=999,num_comments=500)
        again=run_scan(store,[source],fetcher=quick_fetcher(),now=FIXED_NOW+timedelta(minutes=5),today=FIXED_TODAY,force=True)
        self.assertEqual((again["headlines"],again["findings"],again["updated"]),(0,0,0))
        after=store.dashboard_data()
        self.assertEqual(after["headlines"],data["headlines"])
        self.assertEqual(after["findings"],data["findings"])
        self.assertEqual(site.hits("/api"),2)


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class HNDiscussionUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_scoped_metadata_link_and_clean_signal(self):
        self.check(r"""
            const [wire,ask,foreign,malformed,legacy]=normalizeHeadlines([
              {url:"https://example.test/story",source_name:"Hacker News: AI",signal:"340 points and 40 comments on Hacker News\nHN discussion ID: 12345"},
              {url:"https://news.ycombinator.com/item?id=12345",source_name:"Hacker News: Show HN",signal:"2 points and 0 comments on Hacker News\nHN discussion ID: 12345"},
              {url:"https://foreign.test/story",source_name:"Other source",signal:"Other\nHN discussion ID: 12345"},
              {url:"https://example.test/bad",source_name:"Hacker News: AI",signal:"Text\nHN discussion ID: 1&evil"},
              {url:"https://example.test/legacy",source_name:"Hacker News: AI",signal:"340 points and 40 comments on Hacker News"}
            ]);
            assert.equal(wire.signal,"340 points and 40 comments on Hacker News");
            assert.equal(hnDiscussionUrl(wire),"https://news.ycombinator.com/item?id=12345");
            const markup=deskItem(wire,false);
            assert.match(markup,/href="https:\/\/example.test\/story"/);
            assert.match(markup,/href="https:\/\/news.ycombinator.com\/item\?id=12345"/);
            assert.match(markup,/HN discussion/);
            assert.match(markup,/at capture/);
            assert.doesNotMatch(markup,/HN discussion ID:/);
            assert.equal(hnDiscussionUrl(ask),"");
            assert.equal(hnDiscussionUrl(foreign),"");
            assert.equal(hnDiscussionUrl(malformed),"");
            assert.equal(hnDiscussionUrl(legacy),"");
            assert.equal(hnDiscussionUrl({...wire,hnDiscussionId:"123&evil"}),"");
        """)

    def test_normalized_radar_watch_context_and_summary_are_separate(self):
        self.check(r"""
            const [finding]=normalizeFindings([{finding_id:"f",source_name:"Hacker News: AI",source_url:"https://example.test/story",summary:"340 points and 40 comments on Hacker News.",notes:"Community claims.\nHN discussion ID: 12345"}]);
            assert.equal(finding.notes,"Community claims.");
            assert.equal(hnDiscussionUrl(finding),"https://news.ycombinator.com/item?id=12345");
            assert.match(hnAttentionText(finding.summary,finding),/at capture/);
            assert.match(hnDiscussionAction(finding),/HN discussion/);
            const [watch]=normalizeWatchlist([{watch_id:"w",source_lead:"Hacker News: AI",source_url:"https://example.test/story",notes:"Community claims.\nHN discussion ID: 12345"}]);
            assert.match(watchBody(watch),/news.ycombinator.com\/item\?id=12345/);
            assert.doesNotMatch(watchBody(watch),/HN discussion ID:/);
            const [legacy]=normalizeFindings([{finding_id:"f",source_name:"Hacker News: AI",source_url:"https://example.test/story",notes:"340 points and 40 comments on Hacker News."}]);
            assert.equal(hnDiscussionAction(legacy),"");
        """)
