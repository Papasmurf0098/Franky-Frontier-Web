"""A later HN discussion may have a different source event than the first Wire capture."""
import json
import shutil
import unittest
from datetime import timedelta

from franky.scanner import run_scan,_tidy_item
from .helpers import FIXED_NOW,FIXED_TODAY,FakeSite,quick_fetcher,temp_store
from .test_api_sources import hn_hit,JSON_HEADERS,ROBOTS_OK,api_source
from . import test_dashboard_logic as dashboard


class HNPostProvenance(unittest.TestCase):
    def test_invalid_future_date_is_not_bound_to_discussion(self):
        item={"title":"Synthetic","discussion_id":"123","published":"2027-01-01","published_at":"2027-01-01T10:00:00Z"}
        _tidy_item(item,FIXED_TODAY)
        self.assertEqual(item["signal"],"HN discussion ID: 123")
        self.assertEqual(item["published_at"],"")

    def test_same_external_url_new_discussion_preserves_first_wire_event(self):
        store=temp_store(self);site=FakeSite(dict(ROBOTS_OK));self.addCleanup(site.close)
        source=api_source(site.base+"/api",name="Hacker News: AI")
        def scan(now,**overrides):
            site.routes["/api"]=(200,json.dumps({"hits":[hn_hit(points=340,**overrides)]}),JSON_HEADERS)
            return run_scan(store,[source],fetcher=quick_fetcher(),now=now,today=FIXED_TODAY,force=True)
        first="2026-11-03T10:00:00Z";second="2026-11-04T10:00:00Z"
        scan(FIXED_NOW,objectID="12345",created_at=first)
        original=store.dashboard_data(observation_sources=[source],as_of=FIXED_NOW)["headlines"][0]
        self.assertTrue(original["signal"].endswith("HN discussion ID: 12345; posted: "+first))
        now=FIXED_NOW+timedelta(minutes=15)
        scan(now,objectID="67890",created_at=second,title="Show HN: Free local agent app, second discussion")
        data=store.dashboard_data(observation_sources=[source],as_of=now)
        row=data["headlines"][0];finding=data["findings"][0]
        self.assertTrue(row["signal"].endswith("HN discussion ID: 67890; posted: "+second))
        self.assertTrue(finding["notes"].endswith("HN discussion ID: 67890; posted: "+second))
        self.assertEqual(row["published_at"],first)
        self.assertEqual(row["captured_at"],original["captured_at"])
        self.assertEqual(row["later_observed_at"],now.isoformat().replace("+00:00","Z"))
        self.assertNotIn("HN discussion ID",finding["summary"])
        self.assertEqual(row["url"],original["url"])
        self.assertEqual(len(data["headlines"]),1)


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class HNPostProvenanceUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_linked_hn_post_time_does_not_relabel_original_wire_event(self):
        self.check(r"""
            const first="2026-11-03T10:00:00Z",second="2026-11-04T10:00:00Z",captured="2026-11-04T12:00:00Z",generated="2026-11-04T13:00:00Z";
            const row={url:"https://x.test/story",headline:"Story",source_name:"Hacker News: AI",date:"2026-11-03",published_at:first,captured_at:captured,later_observed_at:generated,signal:"2 points and 1 comment on Hacker News\nHN discussion ID: 67890; posted: "+second};
            const [item]=normalizeHeadlines([row],3,generated);
            assert.equal(item.hnDiscussionId,"67890");assert.equal(item.hnDiscussionPostedAt,second);
            assert.equal(item.when,Date.parse(first));assert.equal(item.signal,"2 points and 1 comment on Hacker News");
            assert.equal(sourceEventLabel(item),"First saved HN post");
            assert.match(hnDiscussionAction(item),/href="https:\/\/news.ycombinator.com\/item\?id=67890"/);
            assert.match(hnDiscussionAction(item),/Linked discussion posted/);
            assert.match(hnDiscussionAction(item),/datetime="2026-11-04T10:00:00Z"/);
            assert.doesNotMatch(hnDiscussionAction({...item,publishedAt:second}),/Linked discussion posted/);
            const [old]=normalizeHeadlines([{...row,signal:"2 points and 1 comment on Hacker News\nHN discussion ID: 12345",later_observed_at:""}],3,generated);
            assert.equal(old.hnDiscussionPostedAt,"");assert.equal(sourceEventLabel(old),"HN posted");
            const [bad]=normalizeHeadlines([{...row,signal:"Signal\nHN discussion ID: 67890; posted: 2026-11-31T10:00:00Z"}],3,generated);
            assert.equal(bad.hnDiscussionPostedAt,"");
            assert.equal(hnDiscussionAction({...item,sourceName:"Other"}),"");
        """)
