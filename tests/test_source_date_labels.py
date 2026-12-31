"""A catalog or community event time is not an underlying model/article release."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"), "JavaScript runtime unavailable")
class SourceDateLabels(unittest.TestCase):
    check = dashboard.DashboardLogic.check

    def test_known_exact_api_sources_label_the_event_not_publication(self):
        self.check("""
            const rows=normalizeHeadlines([
              {source_name:"OpenRouter: Free models",date:"2026-11-03",published_at:"2026-11-03T12:00:00Z"},
              {source_name:"Hugging Face: Daily papers",date:"2026-11-03",published_at:"2026-11-03T12:00:00Z"},
              {source_name:"Hacker News: AI",date:"2026-11-03",published_at:"2026-11-03T12:00:00Z"},
              {source_name:"GitHub: New local AI",date:"2026-11-03",published_at:"2026-11-03T12:00:00Z"},
              {source_name:"Hugging Face: Trending GGUF",date:"2026-11-03",published_at:"2026-11-03T12:00:00Z"}
            ]);
            const expected=["Listed","Featured","HN posted","Repo created","Hub repo created"];
            rows.forEach((item,i)=>{
              assert.ok(fixedLabel(item).startsWith(expected[i]+" "));
              assert.ok(agoLabel(item).startsWith(expected[i]+" "));
              assert.ok(timelineStamp(item).label.startsWith(expected[i]+" "));
              assert.match(whenTag(item),new RegExp(expected[i]));
              assert.equal(item.precise,Date.parse("2026-11-03T12:00:00Z"));
            });
            assert.equal(sourceEventLabel({sourceName:"OpenRouter: Free model"}),"");
        """)

    def test_missing_source_time_keeps_seen_or_unknown_label(self):
        self.check("""
            const [row]=normalizeHeadlines([{source_name:"OpenRouter: Free models",captured_at:"2026-11-03T12:00:00Z"}]);
            assert.match(fixedLabel(row),/^Seen /);
            assert.match(agoLabel(row),/^Seen /);
            assert.match(timelineStamp(row).label,/^Seen /);
            assert.equal(row.precise,0);
            assert.equal(fixedLabel({sourceName:"OpenRouter: Free models"}),"Date unknown");
        """)

    def test_radar_date_flags_prevent_catalog_claim_for_capture_fallback(self):
        self.check("""
            const item={sourceName:"Hugging Face: Trending GGUF",date:"2026-11-03",notes:"Flags: publish_date_unknown, speculative. Other detail"};
            assert.equal(findingDateKind(item),"Recorded");
            assert.match(metaLine(item),/Recorded/);
            item.notes="Flags: speculative. Other detail";
            assert.equal(findingDateKind(item),"Hub repo created");
            assert.match(metaLine(item),/Hub repo created/);
            assert.equal(findingDateKind({sourceName:"Unknown",date:"2026-11-03"}),"");
            state.findings=[{id:"a",sourceName:item.sourceName,date:item.date,headline:"Example",notes:item.notes,score:4,priority:"Medium"}];
            assert.match(buildRadarShortlist().text,/Hub repo created: 2026-11-03/);
        """)

    def test_chart_language_covers_source_events_without_changing_bucket_counts(self):
        self.check("""
            state.asOf=Date.parse("2026-11-03T12:15:00Z");
            const rows=normalizeHeadlines([
              {source_name:"Hacker News: AI",published_at:"2026-11-03T12:00:00Z"},
              {source_name:"Hugging Face: Daily papers",published_at:"2026-11-03T12:00:00Z"}
            ]);
            assert.equal(bucketCounts(rows,24,HOUR_MS).reduce((a,b)=>a+b),2);
            assert.match(activityTimeNote(1,2,0),/source-event time/);
            assert.doesNotMatch(activityTimeNote(1,2,0),/by publication time/);
            assert.match(activityTimeNote(1,2,1),/1 without a precise time excluded/);
        """)

    def test_future_exact_source_time_is_not_labeled_as_ago(self):
        self.check("""
            const item={sourceName:"OpenRouter: Free models",publishedAt:new Date(Date.now()+7200000).toISOString()};
            assert.match(agoLabel(item),/source time ahead/i);
            assert.doesNotMatch(agoLabel(item),/ago/);
            assert.match(agoLabel(item),/Listed/);
        """)

    def test_explicit_mlx_catalog_source_has_repository_creation_date_label(self):
        self.check("""
            const [row]=normalizeHeadlines([{source_name:"Hugging Face: Trending MLX",date:"2026-11-03",published_at:"2026-11-03T12:00:00Z"}]);
            assert.match(fixedLabel(row),/^Hub repo created/);
            assert.equal(findingDateKind({sourceName:row.sourceName,date:row.date}),"Hub repo created");
            assert.equal(sourceEventLabel({sourceName:"Hugging Face: Trending MLX impostor"}),"");
        """)

    def test_hermes_latest_api_uses_exact_stable_release_publication(self):
        self.check("""
            const [row]=normalizeHeadlines([{source_name:"Hermes Agent Stable Releases",date:"2026-11-03",published_at:"2026-11-03T12:00:00Z"}]);
            assert.match(fixedLabel(row),/^Released /);
            assert.match(timelineStamp(row).label,/^Released /);
            assert.equal(sourceEventLabel({sourceName:"Hermes Agent canary"}),"");
        """)
