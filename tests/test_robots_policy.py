"""Robots policy regressions, never contacting real publishers."""
import itertools
import re
import unittest

from franky.fetcher import FetchError, RobotsBlocked
from .helpers import FakeSite, quick_fetcher


class RobotsPolicyTests(unittest.TestCase):
    def setUp(self):
        self.site = FakeSite({})
        self.addCleanup(self.site.close)

    def policy(self, rules):
        self.site.routes["/robots.txt"] = rules
        return quick_fetcher()

    def check(self, fetcher, path, allowed):
        self.site.routes[path] = "ok"
        prior = self.site.hits(path)
        if allowed:
            self.assertEqual(fetcher.get(self.site.base + path).text, "ok")
        else:
            with self.assertRaises(RobotsBlocked):
                fetcher.get(self.site.base + path)
        self.assertEqual(self.site.hits(path), prior + int(allowed))

    def test_wildcards_and_exact_end(self):
        f = self.policy("User-agent: *\nDisallow: /private*\nDisallow: /foo$\nDisallow: /search?*secret=\n")
        for path, allowed in [("/private123",False),("/foo",False),("/foobar",True),
                              ("/foo?x=1",True),("/search?q=x&secret=1",False),("/search?q=x",True)]:
            self.check(f, path, allowed)
        self.assertEqual(self.site.hits("/robots.txt"), 1)

    def test_most_specific_and_equivalent_allow_tie(self):
        f = self.policy("User-agent: *\nDisallow: /\nAllow: /public\nDisallow: /public/private\nDisallow: /tie\nAllow: /tie\n")
        for path, allowed in [("/public",True),("/public/private",False),("/tie",True),("/other",False)]:
            self.check(f, path, allowed)

    def test_groups_merge_and_extensions_do_not_terminate(self):
        f = self.policy("User-agent: *\nDisallow: /wild\nUser-agent: Franky\nDisallow: /prefix\n"
                        "User-agent: FRANKYFRONTIER\nDisallow: /first\nSitemap: https://example.test/map\n"
                        "Disallow: /second\nUser-agent: Other\nDisallow: /other\n"
                        "User-agent: frankyfrontier\nDisallow: /third\n")
        for path, allowed in [("/first",False),("/second",False),("/third",False),
                              ("/wild",True),("/prefix",True),("/other",True)]:
            self.check(f,path,allowed)

    def test_wildcard_groups_merge_and_empty_disallow_is_no_rule(self):
        f = self.policy("Disallow: /unscoped\nUser-agent: *\nDisallow:\nDisallow: /a\n"
                        "User-agent: Other\nDisallow: /other\nUser-agent: *\nDisallow: /b\n")
        for path, allowed in [("/a",False),("/b",False),("/unscoped",True),("/other",True)]:
            self.check(f,path,allowed)

    def test_percent_encoding_and_case(self):
        f = self.policy("\ufeffUser-agent: *\nDisallow: /caf\u00e9\nDisallow: /baz\nDisallow: /reserved%2Fpart\n"
                        "Disallow: /literal%2A\nDisallow: /price%24\nDisallow: /bracket[\nDisallow: /UPPER\n")
        for path, allowed in [("/caf%C3%A9",False),("/caf%c3%a9",False),("/%62az",False),
                              ("/reserved%2fpart",False),("/reserved/part",True),
                              ("/literal*",False),("/literal%2A",False),("/price$",False),
                              ("/bracket%5B",False),("/UPPER",False),("/upper",True)]:
            self.check(f,path,allowed)

    def test_unverified_robots_responses_never_fetch_target(self):
        for response in [(304,"",{}),(206,"User-agent: *\nAllow: /",{}),
                         (200,"<!doctype html><html>Challenge</html>",{}),
                         (200,'{"error":"rate limited"}',{}),
                         (200,b"User-agent: *\nDisallow: /\xff",{}),
                         (200,"User-agent: *\nDisallow: /\n" + "#" * 525000,{})]:
            with self.subTest(response=str(response)[:80]):
                f = self.policy(response)
                self.site.routes["/target"] = "must not fetch"
                before = self.site.hits("/robots.txt")
                for _ in range(2):
                    with self.assertRaises(FetchError):
                        f.get(self.site.base + "/target")
                self.assertEqual(self.site.hits("/target"),0)
                self.assertEqual(self.site.hits("/robots.txt"),before+1)

    def test_reads_rules_beyond_old_truncation_boundary(self):
        f = self.policy("User-agent: *\n#" + "x"*501000 + "\nDisallow: /tail\n")
        self.check(f,"/tail",False)

    def test_missing_policy_and_auth_denial(self):
        for code in (404,410,401,403):
            f = self.policy((code,"",{}))
            self.check(f,"/target",code in (404,410))

    def test_redirect_to_wildcard_denial_is_not_requested(self):
        f = self.policy("User-agent: *\nDisallow: /blocked*\n")
        self.site.routes["/hop"] = (302,"",{"Location": "/blocked123"})
        self.site.routes["/blocked123"] = "must not fetch"
        with self.assertRaises(RobotsBlocked):
            f.get(self.site.base + "/hop")
        self.assertEqual(self.site.hits("/blocked123"),0)

    def test_long_wildcard_pattern_has_bounded_work(self):
        f = self.policy("User-agent: *\nDisallow: /" + "*a"*2000 + "*z$\n")
        self.check(f,"/" + "a"*1000,True)

    def test_exact_agent_can_have_no_rules_and_ignores_wildcard(self):
        f = self.policy("User-agent: *\nDisallow: /\nUser-agent: FrankyFrontier\nDisallow:\n")
        self.check(f,"/public",True)

    def test_wildcard_anchor_chunks_cannot_overlap(self):
        f = self.policy("User-agent: *\nDisallow: /foo*foo$\nDisallow: /q/*/end$\n")
        for path, allowed in [("/foo",True),("/foofoo",False),("/q/a/end",False),
                              ("/q/a/end/trailing",True),("/q/a/end/end",False)]:
            self.check(f,path,allowed)

    def test_conflicting_non_equivalent_equal_length_rules_deny(self):
        f = self.policy("User-agent: *\nDisallow: /a*b\nAllow: /ab*\n")
        self.check(f,"/ab",False)

    def test_unreliable_lengths_or_unknown_statuses_deny(self):
        for response in [(200,"User-agent: *\nAllow: /",{"Content-Length":"100"}),
                         (204,"",{}),(400,"",{}),(451,"",{}),
                         (200,"User-agent: *\nAllow: /",{"Content-Range":"bytes 0-20/200"}),
                         (200,"User-agent: *\nDisallow /private",{}),
                         (200,"User-agent: *\nDisallow: /private%XZ",{})]:
            f = self.policy(response)
            with self.assertRaises(FetchError):
                f.get(self.site.base + "/target")
            self.assertEqual(self.site.hits("/target"),0)

    def test_same_origin_robots_redirect_applies_actual_rules(self):
        f = self.policy((302,"",{"Location":"/rules.txt"}))
        self.site.routes["/rules.txt"] = "User-agent: *\nDisallow: /private*"
        self.check(f,"/private123",False)
        self.check(f,"/public",True)
        self.assertEqual(self.site.hits("/rules.txt"),1)

    def test_bounded_matching_budget_denies_instead_of_ignoring_rules(self):
        f = self.policy("User-agent: *\n" + "Allow: /*\n"*8100)
        self.check(f,"/"+"a"*1000,False)
        from franky.robots import MAX_TARGET_LENGTH, RobotsPolicy
        policy = RobotsPolicy.parse(b"User-agent: *\nAllow: /")
        self.assertFalse(policy.can_fetch("FrankyFrontier", self.site.base + "/" + "a"*MAX_TARGET_LENGTH))

    def test_wildcard_match_agrees_with_small_exhaustive_oracle(self):
        from franky.robots import _Rule
        targets = ["/"+"".join(chars) for size in range(5)
                   for chars in itertools.product("ab",repeat=size)]
        checked = 0
        for size in range(5):
            for chars in itertools.product("ab*",repeat=size):
                path = "/"+"".join(chars)
                for anchored in (False,True):
                    rule = _Rule(False,path,anchored)
                    expression = re.escape(path).replace(r"\*", ".*") + (r"\Z" if anchored else "")
                    for target in targets:
                        self.assertEqual(rule.matches(target),bool(re.match(expression,target)),(path,target,anchored))
                        checked += 1
        self.assertEqual(checked,7502)
