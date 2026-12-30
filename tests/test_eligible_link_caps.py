"""Invalid and foreign links never spend eligible source slots or leak userinfo."""
import json
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

from franky.parsing import canonical_url, external_url
from franky.scanner import ConfigError, load_sources, run_scan
from .helpers import FEED_HEADERS, FIXED_NOW, FIXED_TODAY, FakeSite, quick_fetcher, rss, source_for, temp_store


class EligibleLinkCaps(unittest.TestCase):
    def setUp(self):
        self.store = temp_store(self)
        self.site = FakeSite({"/robots.txt": (200, "User-agent: *\nAllow: /\n", {"Content-Type":"text/plain"})})
        self.addCleanup(self.site.close)

    def scan(self, source, now=FIXED_NOW, force=False):
        return run_scan(self.store, [source], fetcher=quick_fetcher(), now=now, today=FIXED_TODAY, force=force)

    def headlines(self):
        with self.store.reader() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM headlines")]

    def test_feed_cap_counts_only_eligible_same_domain_web_links(self):
        credential = self.site.base.replace("://", "://synthetic:placeholder@")
        host = urlsplit(self.site.base).hostname
        entries = [
            ("Off-domain", "https://example.invalid/elsewhere", "Tue, 03 Nov 2026 11:05:00 GMT", "x"),
            ("Credential", credential+"/credential", "Tue, 03 Nov 2026 11:04:00 GMT", "x"),
            ("Bad port", "http://%s:invalid/port" % host, "Tue, 03 Nov 2026 11:03:00 GMT", "x"),
            ("Newest valid", self.site.base+"/one", "Tue, 03 Nov 2026 11:02:00 GMT", "x"),
            ("Second valid", self.site.base+"/two", "Tue, 03 Nov 2026 11:01:00 GMT", "x"),
            ("Beyond cap", self.site.base+"/three", "Tue, 03 Nov 2026 10:00:00 GMT", "x"),
        ]
        self.site.routes["/feed"]=(200,rss(*entries),FEED_HEADERS)
        source=source_for(self.site.base+"/feed",wire_only=True,max_items=2)
        result=self.scan(source)
        self.assertEqual(result["headlines"],2)
        self.assertEqual({row["url"] for row in self.headlines()},{self.site.base+"/one",self.site.base+"/two"})
        detail=result["sources"][0]["detail"]
        self.assertIn("1 off-domain",detail)
        self.assertIn("2 invalid web links",detail)
        self.assertNotIn("placeholder",detail)
        self.assertEqual(self.site.hits("/one")+self.site.hits("/two")+self.site.hits("/credential"),0)
        self.assertEqual(self.scan(source,now=FIXED_NOW+timedelta(minutes=1),force=True)["headlines"],0)

    def test_page_cap_skips_invalid_ports_and_userinfo_without_losing_article(self):
        host=urlsplit(self.site.base).hostname
        credential=self.site.base.replace("://","://synthetic:placeholder@")
        listing='<html><body><a href="http://%s:invalid/article/bad">Bad</a><a href="%s/article/cred">Credential</a><a href="/article/good">Good</a></body></html>' % (host,credential)
        self.site.routes["/index"]=(200,listing,{"Content-Type":"text/html"})
        self.site.routes["/article/good"]=(200,'<html><head><meta property="og:title" content="New agent app"/><meta property="article:published_time" content="2026-11-03"/></head><body>Useful article</body></html>',{"Content-Type":"text/html"})
        source=source_for(self.site.base+"/index",kind="page",article_path=r"^/article/",max_items=1)
        result=self.scan(source)
        self.assertEqual(result["headlines"],1)
        self.assertEqual(self.headlines()[0]["url"],self.site.base+"/article/good")
        self.assertEqual(self.site.hits("/article/good"),1)
        self.assertEqual(self.site.hits("/article/cred"),0)

    def test_api_cap_skips_credentials_and_invalid_port_without_fetching_result_links(self):
        hits=[
            {"objectID":"1","title":"Credentialed link","url":"https://synthetic:placeholder@example.test/tool","created_at":"2026-11-03T10:00:00Z"},
            {"objectID":"2","title":"Invalid port","url":"https://example.test:invalid/tool","created_at":"2026-11-03T10:00:00Z"},
            {"objectID":"3","title":"Valid link","url":"https://example.test/tool?id=123","created_at":"2026-11-03T10:00:00Z"}
        ]
        self.site.routes["/api"]=(200,json.dumps({"hits":hits}),{"Content-Type":"application/json"})
        result=self.scan(source_for(self.site.base+"/api",kind="api",adapter="hacker_news",wire_only=True,max_items=1))
        self.assertEqual(result["headlines"],1)
        self.assertEqual(self.headlines()[0]["url"],"https://example.test/tool?id=123")
        self.assertIn("2 invalid web links",result["sources"][0]["detail"])

    def test_public_url_helpers_reject_userinfo_and_invalid_authorities(self):
        for bad in ("https://synthetic:placeholder@example.test/path","https://example.test:invalid/path",
                    "https://example.test:99999/path","https://example.test\\ambiguous/path",
                    "https://example.test\n.invalid/path","ftp://example.test/path"):
            for clean in (canonical_url,external_url):
                with self.subTest(clean=clean.__name__,url=bad):
                    with self.assertRaises(ValueError) as error:
                        clean(bad)
                    self.assertNotIn("placeholder",str(error.exception))
        self.assertEqual(external_url("https://example.test:443/path?id=7&utm_source=foo"),"https://example.test:443/path?id=7")

    def test_config_rejects_credentials_without_echoing_them(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"sources.json"
            for url in ("https://synthetic:placeholder@example.test/feed","https://example.test:invalid/feed"):
                path.write_text(json.dumps({"sources":[source_for(url)]}),encoding="utf-8")
                with self.assertRaises(ConfigError) as error:
                    load_sources(path)
                self.assertNotIn("placeholder",str(error.exception))

    def test_fetcher_rejects_credentialed_direct_and_redirect_targets_before_request(self):
        from franky.fetcher import FetchError
        credential=self.site.base.replace("://","://synthetic:placeholder@")+"/credential"
        host=urlsplit(self.site.base).hostname
        with self.assertRaises(FetchError) as direct:
            quick_fetcher().get(credential,allowed_domain=host)
        self.assertIn("credential",direct.exception.reason)
        self.assertNotIn("placeholder",direct.exception.reason)
        self.assertEqual(self.site.hits("/robots.txt"),0)
        self.site.routes["/redirect"]=(302,"",{"Location":credential})
        with self.assertRaises(FetchError) as redirected:
            quick_fetcher().get(self.site.base+"/redirect",allowed_domain=host)
        self.assertIn("credential",redirected.exception.reason)
        self.assertNotIn("placeholder",redirected.exception.reason)
        self.assertEqual(self.site.hits("/redirect"),1)
        self.assertEqual(self.site.hits("/credential"),0)
