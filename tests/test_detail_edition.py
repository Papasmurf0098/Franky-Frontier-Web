"""An open detail remains coherent while a newer edition arrives."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class DetailEdition(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_edition_change_requires_same_record_and_url(self):
        self.check("""
            const old={kind:"radar",id:"f1",sourceUrl:"https://a.test/story",edition:"2026-12-30T06:00:00Z"};
            const row={id:"f1",sourceUrl:old.sourceUrl,summary:"changed"};
            state.findings=[row];state.meta={generatedAt:old.edition};
            assert.equal(detailRefreshStatus(old).status,"current");
            state.meta.generatedAt="2026-12-30T09:00:00Z";
            const latest=detailRefreshStatus(old);
            assert.equal(latest.status,"available");assert.equal(latest.item,row);
            state.findings=[{...row,sourceUrl:"https://b.test/story"}];
            assert.equal(detailRefreshStatus(old).status,"missing");
            state.findings=[{...row,id:"f2"}];
            assert.equal(detailRefreshStatus(old).status,"missing");
            assert.equal(detailRefreshStatus(null).status,"current");
        """)

    def test_watch_edition_lookup_does_not_transfer_to_another_row(self):
        self.check("""
            const old={kind:"watch",id:"w1",sourceUrl:"https://a.test/watch",edition:"2026-12-30T06:00:00Z"};
            const row={id:"w1",sourceUrl:old.sourceUrl,needs:"new evidence"};
            state.meta={generatedAt:"2026-12-30T09:00:00Z"};
            state.watchlist=[row,{id:"w2",sourceUrl:old.sourceUrl}];
            state.findings=[{id:"w1",sourceUrl:old.sourceUrl}];
            assert.equal(detailRefreshStatus(old).item,row);
            state.watchlist=[{id:"w2",sourceUrl:old.sourceUrl}];
            assert.equal(detailRefreshStatus(old).status,"missing");
        """)
