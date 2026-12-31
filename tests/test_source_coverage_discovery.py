"""Discover publisher labels with older coverage without conflating health and counts."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class SourceCoverageDiscovery(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_coverage_categories_are_exclusive_and_unknown_is_not_empty(self):
        self.check("""
          const evidence=(latest,retained)=>sourceCoverageEvidence({retained_wire_count:retained},latest);
          assert.equal(evidence(2,8).group,"mixed");assert.equal(evidence(2,8).older,6);
          assert.equal(evidence(0,8).group,"archive-only");
          assert.equal(evidence(4,4).group,"latest");
          assert.equal(evidence(0,0).group,"none");
          assert.equal(evidence(0,undefined).group,"unknown");
          assert.equal(evidence(2,1).group,"unknown");
          assert.equal(evidence(2,1).older,null);
          assert.equal(sourceCoverageEvidence({},0,8).group,"archive-only");
        """)

    def test_coverage_filter_and_older_count_order_preserve_health_predicate(self):
        self.check("""
          const rows=[{name:"A",status:"ok",retained_wire_count:10},{name:"B",status:"error",retained_wire_count:7},
            {name:"C",status:"ok",retained_wire_count:2},{name:"D",status:"ok"},{name:"E",status:"ok",retained_wire_count:0}];
          const latest=new Map([["A",5],["B",0],["C",2]]);
          const map=new Map(rows.map(x=>[x.name,sourceCoverageEvidence(x,latest.get(x.name)||0)]));
          const counts=sourceCoverageCounts(rows,map);
          assert.deepEqual(counts,{"mixed":1,"archive-only":1,"latest":1,"none":1,"unknown":1});
          assert.deepEqual(selectSourceHealth(rows,"",false,false,"",Date.now(),"older","",map).map(x=>x.name),["B","A","C","E","D"]);
          assert.deepEqual(selectSourceHealth(rows,"",true,false,"",Date.now(),"health","archive-only",map).map(x=>x.name),["B"]);
          assert.deepEqual(selectSourceHealth(rows,"A",false,true,"",Date.now(),"health","archive-only",map),[]);
          assert.deepEqual(selectSourceHealth(rows,"",false,false,"",Date.now(),"health","unknown",map).map(x=>x.name),["D"]);
        """)
