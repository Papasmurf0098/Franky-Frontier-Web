"""Feed boundaries and conditional validation without live publisher requests."""
import unittest
from datetime import timedelta
from franky.parsing import FeedError, looks_like_feed, parse_feed
from franky.fetcher import FetchResult
from franky.scanner import run_scan
from .helpers import FIXED_NOW, FIXED_TODAY, FEED_HEADERS, FakeSite, quick_fetcher, rss, source_for, temp_store

BASE="https://example.test/"
DATE="Wed, 04 Nov 2026 10:00:00 GMT"

class FeedResponseIntegrity(unittest.TestCase):
    def test_document_type_and_page_autodetection(self):
        for value,kind in [
            ('<!DOCTYPE html><html><body>login secret</body></html>',"HTML"),
            ('{"secret":"not a feed"}',"JSON"),
            ('<html><item><title>Not news</title><link>https://example.test/fake</link></item></html>',"HTML"),
            ('<payload><item><title>Not news</title><link>https://example.test/fake</link></item></payload>',"supported feed")]:
            with self.subTest(value=value),self.assertRaises(FeedError) as err:
                parse_feed(value,BASE)
            self.assertIn(kind,str(err.exception))
            self.assertNotIn("secret",str(err.exception))
        self.assertFalse(looks_like_feed('<html><!-- <rss> --><body><feedback>Not a feed</feedback></body></html>'))
        self.assertFalse(looks_like_feed('<feedback>Not a feed</feedback>'))
        self.assertTrue(looks_like_feed('<?xml version="1.0"?><!-- comment --><rss version="2.0">'))
        self.assertTrue(looks_like_feed('<a:feed xmlns:a="http://www.w3.org/2005/Atom">'))
        self.assertTrue(looks_like_feed('<!DOCTYPE rss><rss>'))
        with self.assertRaises(FeedError):
            parse_feed('<!DOCTYPE rss><rss><channel/></rss>',BASE)

    def test_only_direct_entries_from_supported_container(self):
        xml='<rss xmlns:x="https://example.test/extension"><channel><item><title>Real</title><link>/real</link></item><x:item><title>Wrong namespace</title><link>/namespace</link></x:item><x:extension><item><title>Nested</title><link>/nested</link></item></x:extension></channel><item><title>Outside</title><link>/outside</link></item></rss>'
        self.assertEqual([r["link"] for r in parse_feed(xml,BASE)],[BASE+"real"])
        atom='<feed xmlns="http://www.w3.org/2005/Atom" xmlns:x="urn:test"><entry><title>Real</title><link href="/real"/></entry><x:entry><title>Wrong</title><link href="/wrong"/></x:entry><x:extension><entry><title>Nested</title><link href="/nested"/></entry></x:extension></feed>'
        self.assertEqual([r["link"] for r in parse_feed(atom,BASE)],[BASE+"real"])
        rdf='<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/"><channel><title>Example</title></channel><item rdf:about="/real"><title>Real</title><link>/real</link></item></rdf:RDF>'
        self.assertEqual([r["link"] for r in parse_feed(rdf,BASE)],[BASE+"real"])
        with self.assertRaises(FeedError):
            parse_feed("<rss><item><title>Wrong root child</title><link>/wrong</link></item></rss>",BASE)
        with self.assertRaises(FeedError):
            parse_feed(rdf.replace("<channel><title>Example</title></channel>",""),BASE)

    def test_atom_xml_base_keeps_exact_resolved_url(self):
        xml='<feed xmlns="http://www.w3.org/2005/Atom" xml:base="/news/"><entry xml:base="2026/"><title>Real</title><link rel="self" href="feed"/><link rel="alternate" xml:base="dec/" href="one"/></entry><entry><title>Absolute</title><link href="https://other.test/else"/></entry></feed>'
        rows=parse_feed(xml,BASE+"rss/index.xml")
        self.assertEqual([r["link"] for r in rows],[BASE+"news/2026/dec/one","https://other.test/else"])
        empty='<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Empty</title><link href=" "/></entry><entry xmlns:x="urn:x"><title>Extension only</title><x:link href="/fake"/></entry></feed>'
        self.assertEqual(parse_feed(empty,BASE),[])

class ConditionalIntegrity(unittest.TestCase):
    def setUp(self):
        self.store=temp_store(self)
        self.site=FakeSite({"/robots.txt":(200,"User-agent: *\nAllow: /",{})})
        self.addCleanup(self.site.close)
        self.source=source_for(self.site.base+"/feed",wire_only=True)

    def run_at(self,n,source=None,force=False,fetcher=None):
        moment=FIXED_NOW+timedelta(hours=n)
        return run_scan(self.store,[source or self.source],fetcher=fetcher or quick_fetcher(),force=force,now=moment,today=FIXED_TODAY)

    def test_unsolicited_304_is_failure_not_new_success(self):
        self.site.routes["/feed"]=(304,"",{})
        result=self.run_at(0)
        state=self.store.source_state(self.source["url"])
        self.assertEqual(result["sources"][0]["status"],"error")
        self.assertIn("304",state["detail"])
        self.assertFalse(state.get("last_success"))
        self.assertEqual(self.site.hits("/feed"),1)

    def test_force_304_cannot_claim_previous_validators_were_sent(self):
        self.site.routes["/feed"]=(200,rss(("Real",self.site.base+"/real",DATE,"Useful news.")),{**FEED_HEADERS,"ETag":'"v1"'})
        self.assertEqual(self.run_at(0)["headlines"],1)
        self.site.routes["/feed"]=(304,"",{})
        result=self.run_at(1,force=True)
        self.assertEqual(result["sources"][0]["status"],"error")
        self.assertEqual(self.store.source_state(self.source["url"])["last_success"],"2026-11-04T12:00:00Z")
        self.assertFalse(any(k.lower()=="if-none-match" for k in self.site.requests[-1][1]))
        # A subsequent truly conditional response can confirm the last successful representation.
        result=self.run_at(3)
        self.assertEqual(result["sources"][0]["status"],"not_modified")
        self.assertEqual(self.site.requests[-1][1].get("If-None-Match"),'"v1"')

    def test_rolling_query_never_reuses_another_url_validator(self):
        calls=[]
        class Fake:
            def get(self,url,**kw):
                calls.append((url,kw))
                return FetchResult(url,url,200,rss(("Real",BASE+"real",DATE,"News.")),etag='"v1"',last_modified="Wed, 04 Nov 2026 10:00:00 GMT")
        src=source_for(BASE+"feed?since={epoch_days_ago:7}",wire_only=True)
        self.run_at(0,src,fetcher=Fake())
        self.run_at(25,src,fetcher=Fake())
        self.assertNotEqual(calls[0][0],calls[1][0])
        self.assertEqual([x[1]["etag"] for x in calls],["",""])
        self.assertEqual([x[1]["last_modified"] for x in calls],["",""])
        self.assertFalse(self.store.source_state(src["url"]).get("etag"))

    def test_page_listing_with_feed_example_uses_configured_article_links(self):
        self.site.routes["/news"]=(200,'<html><head><title>News</title></head><body><!-- <rss> example --><a href="/news/real">Real article</a></body></html>',{})
        self.site.routes["/news/real"]=(200,'<html><head><title>Released real AI tool</title><meta property="article:published_time" content="2026-11-04T10:00:00Z"></head><body><article><p>A new tool is available for local workflows with detailed documentation.</p></article></body></html>',{})
        src=source_for(self.site.base+"/news",kind="page",wire_only=True,article_path=r"^/news/[^/]+$")
        result=self.run_at(0,src)
        self.assertEqual(result["sources"][0]["status"],"ok")
        self.assertEqual(result["headlines"],1)
        self.assertEqual(self.site.hits("/news/real"),1)

    def test_atom_external_base_does_not_override_source_boundary(self):
        self.site.routes["/feed"]=(200,'<feed xmlns="http://www.w3.org/2005/Atom" xml:base="https://other.test/"><entry><title>External</title><link href="relative"/><published>2026-11-04T10:00:00Z</published></entry><entry><title>Real</title><link href="'+self.site.base+'/real"/><published>2026-11-04T10:00:00Z</published></entry></feed>',FEED_HEADERS)
        result=self.run_at(0)
        self.assertEqual(result["sources"][0]["status"],"ok")
        self.assertIn("off-domain",result["sources"][0]["detail"])
        self.assertEqual(result["headlines"],1)
        self.assertEqual(self.site.hits("/real"),0)
        with self.store.reader() as conn:
            self.assertEqual([r[0] for r in conn.execute("SELECT url FROM headlines")],[self.site.base+"/real"])
