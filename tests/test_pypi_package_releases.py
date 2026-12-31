"""Release-listing coverage must retain exact package identity and event provenance."""
import json
import shutil
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from franky.fetcher import FetchResult
from franky.scanner import ConfigError, load_sources, run_scan
from .helpers import FIXED_NOW, FIXED_TODAY, rss, temp_store
from . import test_dashboard_logic as dashboard

CONFIG = Path(__file__).resolve().parents[1]/"config"/"sources.json"
NAMES = {"mlx": "MLX PyPI packages", "sherpa-onnx": "sherpa-onnx PyPI packages"}
DATE = "Wed, 04 Nov 2026 10:00:00 GMT"

def source(project="mlx"):
    return next(s for s in load_sources(CONFIG) if s["name"] == NAMES[project])

def link(project, version):
    return "https://pypi.org/project/%s/%s/" % (project, version)

class PackageFeed(unittest.TestCase):
    def test_exact_config_and_safe_bounds(self):
        for project in NAMES:
            s=source(project)
            self.assertEqual(s["url"],"https://pypi.org/rss/project/%s/releases.xml" % project)
            self.assertEqual(s["pypi_project"],project)
            self.assertTrue(s["wire_only"])
            self.assertFalse(s["read_articles"])
            self.assertEqual((s["cadence_hours"],s["max_items"]),(24,3))
            for bad in ({"url":"https://pypi.org/rss/project/other/releases.xml"},
                        {"pypi_project":"MLX"},{"name":"Other"},{"wire_only":False},
                        {"read_articles":True},{"max_items":4},{"cadence_hours":12},{"pypi_project":None},{"pypi_project":[]},{"recover_recent_feed_gaps":True}):
                with self.subTest(project=project,bad=bad), tempfile.TemporaryDirectory() as folder:
                    path=Path(folder)/"sources.json"
                    path.write_text(json.dumps({"sources":[dict(s,**bad)]}))
                    with self.assertRaises(ConfigError):load_sources(path)
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"sources.json"
                missing=dict(s);missing.pop("pypi_project")
                path.write_text(json.dumps({"sources":[missing]}))
                with self.assertRaises(ConfigError):load_sources(path)

    def test_exact_identity_and_triplet_filter_before_cap_and_no_article_reads(self):
        for project in NAMES:
            with self.subTest(project=project):
                s=source(project);store=temp_store(self)
                entries=[
                    ("2.0.9rc1",link(project,"2.0.9rc1"),DATE,"preview"),
                    ("2.0.8",link(project,"2.0.7"),DATE,"mismatch"),
                    ("2.0.6",link("not-"+project,"2.0.6"),DATE,"other package"),
                    ("2.0.5",link(project,"2.0.5")+"?download=1",DATE,"not exact"),
                    ("2.0.4",link(project,"2.0.4"),DATE,"volatile project metadata"),
                    ("2.0.3",link(project,"2.0.3"),DATE,"another description"),
                    ("2.0.2",link(project,"2.0.2"),DATE,"description"),
                    ("2.0.1",link(project,"2.0.1"),DATE,"beyond cap"),
                ]
                class Replay:
                    def __init__(self):self.calls=[];self.body=rss(*entries)
                    def get(self,url,**kw):
                        self.calls.append(url)
                        self_outer.assertEqual(url,s["url"])
                        self_outer.assertEqual(kw["allowed_domain"],"pypi.org")
                        return FetchResult(url,url,200,self.body)
                self_outer=self; fetch=Replay()
                first=run_scan(store,[s],fetcher=fetch,now=FIXED_NOW,today=FIXED_TODAY)
                self.assertEqual((first["headlines"],first["findings"],first["watchlist"]),(3,0,0))
                self.assertIn("4 package entries outside exact triplet/link scope omitted",first["sources"][0]["detail"])
                data=store.dashboard_data()
                self.assertEqual({r["url"] for r in data["headlines"]},{link(project,n) for n in ["2.0.4","2.0.3","2.0.2"]})
                for row in data["headlines"]:
                    self.assertIn("package",row["headline"].lower())
                    self.assertIn("PyPI package listing",row["summary"])
                    self.assertEqual(row["published_at"],"2026-11-04T10:00:00Z")
                    self.assertNotIn("volatile",row["summary"])
                fetch.body=rss(*[(t,u,d,"updated project-wide description") for t,u,d,_ in entries])
                again=run_scan(store,[s],fetcher=fetch,now=FIXED_NOW+timedelta(days=1),today=FIXED_TODAY+timedelta(days=1))
                self.assertEqual((again["headlines"],again["findings"],again["updated"]),(0,0,0))
                self.assertEqual(fetch.calls,[s["url"],s["url"]])

    def test_only_previews_is_a_read_but_missing_event_date_stays_unknown(self):
        s=source("mlx");store=temp_store(self)
        class Replay:
            def __init__(self):self.body=rss(("2.0.0rc1",link("mlx","2.0.0rc1"),DATE,""))
            def get(self,url,**kw):return FetchResult(url,url,200,self.body,etag='"package-feed"')
        fetch=Replay()
        first=run_scan(store,[s],fetcher=fetch,now=FIXED_NOW,today=FIXED_TODAY)
        self.assertEqual(first["sources"][0]["status"],"ok")
        self.assertEqual(first["headlines"],0)
        self.assertIn("1 package entry outside exact triplet/link scope omitted",first["sources"][0]["detail"])
        fetch.body=rss(("2.0.0",link("mlx","2.0.0"),"",""))
        second=run_scan(store,[s],fetcher=fetch,now=FIXED_NOW+timedelta(days=1),today=FIXED_TODAY+timedelta(days=1))
        self.assertEqual(second["headlines"],1)
        row=store.dashboard_data()["headlines"][0]
        self.assertEqual((row["date"],row["published_at"]),("",""))


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class PackageEventUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check
    def test_package_date_filter_share_and_exact_source_type(self):
        self.check(r"""
          const rows=normalizeHeadlines([
            {url:"https://pypi.org/project/mlx/0.33.0/",source_name:"MLX PyPI packages",company:"Apple MLX",date:"2026-11-03",published_at:"2026-11-03T12:00:00Z"},
            {url:"https://pypi.org/project/sherpa-onnx/2.0.4/",source_name:"sherpa-onnx PyPI packages",company:"sherpa-onnx",date:"2026-11-03"},
            {url:"https://x.test/release",source_name:"MLX Audio Releases",company:"MLX Audio",date:"2026-11-03"},
            {url:"https://x.test/other",source_name:"MLX PyPI packages impostor",headline:"MLX package version"}]);
          assert.equal(wireEventType(rows[0]),"package");
          assert.equal(wireEventType(rows[1]),"package");
          assert.equal(wireEventType(rows[2]),"release");
          assert.equal(wireEventType(rows[3]),"other");
          assert.match(fixedLabel(rows[0]),/^Package listed /);
          assert.match(fixedLabel(rows[1]),/^Package listed /);
          assert.match(timelineStamp(rows[0]).label,/^Package listed /);
          const selection=selectWireRows(rows,{eventType:"package"});
          assert.equal(selection.pool.length,2);
          assert.equal(selection.eventCounts.get("package"),2);
          assert.equal(selection.eventCounts.get("release"),1);
          assert.equal(selectWireRows(rows,{eventType:"package",family:"Apple MLX"}).pool.length,1);
          const shared=parseViewHash(makeSharedFragment("wire",{eventType:"package",family:"Apple MLX",scope:"all"}));
          assert.equal(shared.shared.eventType,"package");
          assert.equal(shared.shared.family,"Apple MLX");
          assert.equal(shared.shared.scope,"all");
        """)

    def test_source_health_offers_exact_primary_setup_references(self):
        self.check(r"""
          const mlx={name:"MLX PyPI packages",url:"https://pypi.org/rss/project/mlx/releases.xml",status:"ok"};
          const speech={name:"sherpa-onnx PyPI packages",url:"https://pypi.org/rss/project/sherpa-onnx/releases.xml",status:"ok"};
          state.sources=[mlx,speech];
          const m=sourceCard(mlx,1), s=sourceCard(speech,1);
          assert.match(m,/https:\/\/ml-explore.github.io\/mlx\/build\/html\/install.html/);
          assert.match(s,/https:\/\/k2-fsa.github.io\/sherpa\/onnx\/python\/install.html/);
          assert.match(s,/https:\/\/k2-fsa.github.io\/sherpa\/onnx\/tts\/faq.html/);
          assert.match(m,/package listings.*not.*compatibility/i);
          assert.match(s,/rel="noopener noreferrer"/);
          assert.doesNotMatch(sourceCard({...mlx,url:"https://evil.test/rss"},0),/Official setup/);
          assert.doesNotMatch(sourceCard({...mlx,name:"MLX PyPI packages impostor"},0),/Official setup/);
        """)
