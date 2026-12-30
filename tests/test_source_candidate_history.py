"""Saved source-level candidate metrics are not final published output counts."""
import json
import shutil
import unittest

from franky.scan_history import summarize_source_history
from . import test_dashboard_logic as dashboard


class CandidateHistory(unittest.TestCase):
    def test_only_successful_reads_with_valid_pairs_are_counted_by_identity(self):
        url="https://example.test/feed"
        configs=[{"name":"P","url":url}]
        outcomes=[
            {"name":"P","url":url,"status":"ok","seen":10,"emitted":3},
            {"name":"P","url":url,"status":"ok","seen":5,"emitted":0},
            {"name":"P","url":url,"status":"ok","seen":2,"emitted":9},
            {"name":"P","url":url,"status":"ok","seen":True,"emitted":0},
            {"name":"P","url":url,"status":"not_modified","seen":0,"emitted":0},
            {"name":"P","url":url,"status":"error","seen":4,"emitted":2},
            {"name":"P","status":"ok","seen":8,"emitted":1},
            {"name":"P","url":"https://other.test/feed","status":"ok","seen":100,"emitted":10},
            {"name":"P","status":"ok"}
        ]
        rows=[{"run_id":f"FF-2026-12-30-0000{i:02d}","sources_json":json.dumps([row])} for i,row in enumerate(outcomes)]
        result=summarize_source_history(rows,configs)[url]
        self.assertEqual(result["exact"]["read"],4)
        self.assertEqual(result["name_only"]["read"],2)
        self.assertEqual(result["candidate_metrics"],{
            "exact":{"checks":2,"missing":2,"seen":15,"candidates":3,"zero":1},
            "name_only":{"checks":1,"missing":1,"seen":8,"candidates":1,"zero":0},
        })

    def test_unsafe_aggregate_is_not_published_as_a_precise_number(self):
        url="https://example.test/feed"
        outcomes=[{"name":"P","url":url,"status":"ok","seen":2**53-1,"emitted":0},
                  {"name":"P","url":url,"status":"ok","seen":1,"emitted":1}]
        rows=[{"run_id":f"FF-2026-12-30-0000{i:02d}","sources_json":json.dumps([row])} for i,row in enumerate(outcomes)]
        metric=summarize_source_history(rows,[{"name":"P","url":url}])[url]["candidate_metrics"]["exact"]
        self.assertEqual(metric,{"checks":1,"missing":1,"seen":2**53-1,"candidates":0,"zero":1})


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class CandidateHistoryUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check
    def test_optional_metrics_disclose_missing_and_never_claim_final_output(self):
        self.check("""
          const blank=Object.fromEntries(Object.keys(SCAN_BUCKET_LABELS).map(key=>[key,0]));
          const row={name:"P",recent_checks:{attempts:6,exact:{...blank,read:3,unchanged:1},name_only:{...blank,read:2},
            other_url:0,not_listed:0,missing_coverage:0,candidate_metrics:{
              exact:{checks:2,missing:1,seen:10,candidates:3,zero:1},
              name_only:{checks:1,missing:1,seen:8,candidates:0,zero:1}
            }}};
          const m=sourceRecentHistoryMarkup(row);
          assert.match(m,/10 examined/);assert.match(m,/3 passed forward/);
          assert.match(m,/1 of 2 successful reads/);assert.match(m,/1 successful read with counts unavailable/);
          assert.match(m,/not final published outputs/);assert.match(m,/name-only/i);
          row.recent_checks.candidate_metrics.exact.candidates=99;
          assert.doesNotMatch(sourceRecentHistoryMarkup(row),/99 passed forward/);
          delete row.recent_checks.candidate_metrics;
          assert.doesNotMatch(sourceRecentHistoryMarkup(row),/passed forward/);
        """)
