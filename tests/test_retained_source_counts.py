"""Source retained counts come from the same exact-name snapshot, not the capped view."""
import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from franky.site import build_site
from .helpers import FIXED_NOW, temp_store
from . import test_dashboard_logic as dashboard


class RetainedSourceCounts(unittest.TestCase):
    def test_complete_counts_agree_with_supplement_without_changing_latest(self):
        store=temp_store(self)
        with store.transaction() as conn:
            for i in range(151):
                conn.execute("""INSERT INTO headlines (url,run_id,date,captured_at,headline,desk,source_name)
                            VALUES (?, 'r','2026-11-03','2026-11-03T12:00:00Z','A','Industry','A')""",(f"https://a.test/{i:03}",))
            for url,name in [("https://z.test/old","B"),("https://z.test/retired","Retired")]:
                conn.execute("""INSERT INTO headlines (url,run_id,date,captured_at,headline,desk,source_name)
                            VALUES (?, 'r','2026-11-02','2026-11-02T12:00:00Z','B','Industry',?)""",(url,name))
        configs=[{"name":"A","url":"https://a.test/feed"},{"name":"B","url":"https://b.test/feed"},
                 {"name":"New","url":"https://new.test/feed"},{"name":"Retired","url":"https://r.test/feed","enabled":False}]
        with TemporaryDirectory() as tmp:
            out=build_site(store,Path(__file__).resolve().parents[1]/"site",Path(tmp)/"dist",now=FIXED_NOW,sources=configs)
            data=json.loads((out/"data.json").read_text());extra=json.loads((out/"wire-more.json").read_text())
        self.assertEqual(len(data["headlines"]),150)
        self.assertEqual(extra["total_count"],153)
        self.assertEqual({x["name"]:x["retained_wire_count"] for x in data["sources"]},{"A":151,"B":1,"New":0})
        self.assertEqual(sum(x["source_name"]=="B" for x in data["headlines"]),0)
        self.assertEqual(sum(x["source_name"]=="B" for x in data["headlines"]+extra["headlines"]),1)

    def test_ambiguous_config_name_is_not_a_count(self):
        store=temp_store(self)
        configs=[{"name":"A","url":"https://a.test/feed"},{"name":"a","url":"https://b.test/feed"}]
        data=store.dashboard_data(observation_sources=configs,include_configured_sources=True,as_of=FIXED_NOW)
        self.assertTrue(all("retained_wire_count" not in x for x in data["sources"]))


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class RetainedSourceLogic(unittest.TestCase):
    check=dashboard.DashboardLogic.check
    def test_missing_and_invalid_counts_remain_unknown_until_verified_archive(self):
        self.check(r"""
          assert.equal(sourceRetainedCount({retained_wire_count:12},5),12);
          assert.equal(sourceRetainedCount({retained_wire_count:0},0),0);
          for(const bad of [undefined,null,-1,"12",3,Infinity,NaN,3.1]) assert.equal(sourceRetainedCount({retained_wire_count:bad},5),null);
          assert.equal(sourceRetainedCount({},5,11),11);
          assert.equal(sourceRetainedCount({retained_wire_count:10},5,11),11);
          assert.equal(sourceRetainedCount({retained_wire_count:10},5,3),null);
        """)
    def test_older_only_exact_browse_and_known_zero(self):
        self.check(r"""
          const a={name:"A",status:"ok",retained_wire_count:7};
          const older=sourceCard(a,0);
          assert.match(older,/0 latest/);
          assert.match(older,/7 retained Wire/);
          assert.match(older,/data-retained-source="A"/);
          assert.match(older,/recorded publisher name/i);
          assert.match(sourceCard(a,3),/3 on the wire \(latest view\)/);
          assert.match(sourceCard(a,3),/7 retained Wire/);
          assert.match(sourceCard({name:"B",status:"ok"},0),/Search retained Wire/);
          assert.match(sourceCard({name:"B",status:"ok"},0),/Retained count unavailable/);
          assert.match(sourceCard({name:"C",status:"ok",retained_wire_count:0},0),/0 retained Wire/);
          assert.doesNotMatch(sourceCard({name:"C",status:"ok",retained_wire_count:0},0),/data-retained-source/);
        """)
