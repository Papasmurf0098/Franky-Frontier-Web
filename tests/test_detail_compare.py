"""A score dialog starts comparison only from its exact current saved evidence."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class DetailCompare(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_detail_comparison_can_be_started_without_global_mode(self):
        self.check("""
          const item={id:"a",sourceUrl:"https://x.test/a",sourceName:"P",headline:"A"};
          state.findings=[item];state.meta={generatedAt:"2026-12-30T10:00:00Z"};
          assert.equal(compareButton(item),"");
          assert.match(compareButton(item,true),/data-compare-detail/);
          assert.match(compareButton(item,true),/data-compare-detail-jump/);
          activeDetail={kind:"radar",id:item.id,sourceUrl:item.sourceUrl,sourceName:item.sourceName,edition:state.meta.generatedAt};
          assert.ok(allowDetailCompare(compareKey(item)));
          assert.ok(toggleDetailCompare(compareKey(item)));
          assert.ok(state.compareMode);
          assert.deepEqual(comparedRows(),[item]);
          assert.ok(toggleDetailCompare(compareKey(item)));
          assert.equal(comparedRows().length,0);
        """)

    def test_old_or_changed_publisher_evidence_cannot_select_current_record(self):
        self.check("""
          const item={id:"a",sourceUrl:"https://x.test/a",sourceName:"P",headline:"A"};
          const key=compareKey(item);
          state.findings=[item];state.meta={generatedAt:"2026-12-30T10:00:00Z"};
          activeDetail={kind:"radar",id:item.id,sourceUrl:item.sourceUrl,sourceName:item.sourceName,edition:"2026-12-30T09:00:00Z"};
          assert.ok(!allowDetailCompare(key));assert.ok(!toggleDetailCompare(key));
          assert.equal(state.compareKeys.length,0);
          activeDetail.edition=state.meta.generatedAt;state.findings=[{...item,sourceName:"Other"}];
          assert.ok(!allowDetailCompare(key));
          assert.ok(!allowDetailCompare(compareKey(state.findings[0])));
          assert.equal(detailRefreshStatus({...activeDetail,edition:"2026-12-30T09:00:00Z"}).status,"missing");
          state.findings=[item];activeDetail.kind="watch";
          assert.ok(!allowDetailCompare(key));
        """)
