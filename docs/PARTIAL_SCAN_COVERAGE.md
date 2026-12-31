# Partial source coverage

## Audit (2026-12-31)

On the saved scan-state at 74bb8be3f0d4d300799d7d627b6142c524d2a383,
136 scan records contained one successful source outcome with an explicit
article-level failure diagnostic: OpenAI News in FF-2026-11-16-194351.
None occurred in the most recent 50 saved attempts. Previously that
historical outcome was classified as a full read. A source can emit
useful headlines while leaving some article requests unsuccessful.

## Changes and scope

- Store the collector's boolean partial-coverage outcome with each new
  saved scan source result and expose it in the scan result. Older records
  are recognized only when their saved scanner-generated diagnostic has
  the explicit article-failure count and successful read status. Unknown
  or contradictory flags remain unclassified.
- Keep the source-status/cadence/circuit logic intact. The scanner's
  existing incomplete-article behavior suppresses validators for the next
  eligible read. No retry gate, robots permission or scan schedule changes.
- Export a separate partial bucket in saved history, not a simultaneous
  full read. Include it in attention filtering, exact-source history,
  source issue sorting and the masthead; retain counts and useful results.
  Old snapshots without the additive bucket remain readable. Exclude
  separately classified partial reads from full-read candidate totals.
- Mark the latest partial source check as a warning and make it discoverable
  in Sources → Needs attention. A later complete read clears the warning.

## Verification and handoff

Synthetic local HTTP feed: two fresh articles, one complete and one
temporarily unavailable. The first scan saves one headline and a partial
read, not a total failure; the next normally eligible scan recovers the
other article and restores validators, producing one complete read. No
additional network requests are introduced by the reporting change.
The before/after classification of the one historic saved read is
read → partial. Recent history and the latest actual production edition
do not contain this failure, so no immediate live metric improvement is
claimed. Simulated JS tests verify masthead, history, source issue view,
and compatibility; no physical-device testing. A disposable DOM replay of
the published 85-source edition with one synthetic partial outcome in each
relevant view confirmed the source in Needs attention and the scan in the
issues filter, with one data fetch and zero DOM errors in both UTC and
America/New_York. Disposable rebuild from that saved SQL also preserved all 891 latest
headlines, 481 Radar findings, 116 Watchlist items and 45 guides exactly;
85 sources and 50 recent scans remained. Production data was unchanged.

Next: once approved and merged, verify the next naturally published
snapshot; only classify real partial outcomes as such.

Full suite: 831 tests passed in UTC and 831 in America/New_York; doctor ready.

## Compatibility correction after review

The pre-deployment dashboard (schema 3) would accept a schema-3 payload
with a new nonzero partial bucket, then reject its coverage sum and fail
to show the warning. This is a real data-contract incompatibility, not a
cosmetic additive change. Advance the publisher and reader to data
schema 4; leave the unchanged Wire supplement at version 2. The new
reader continues to recognize schema 3 observation/catalog/source/history
evidence and schema 2 without those capabilities. Same-edition schema
upgrades remain ordered; unsupported versions trigger the existing
reload notice. A missing required partial bucket in version 4 coverage
or per-source counts is unavailable rather than assumed zero. For legacy
version 3 latest-source notes, the reader can recognize the exact
scanner diagnostic; historical aggregated v3 counts cannot be corrected
until the publisher is upgraded.

A disposable build from actual saved SQL preserved every headline,
finding, Watchlist item and guide. An already-open production schema-3
HTML document loaded the real v3 snapshot, rejected the v4 update with
the format-changed notice and retained its old data. The new reader
accepted the real v3 snapshot, then the v4 rebuild with a synthetic
partial outcome, retained all 28 observed rows and seven catalog rows,
displayed the partial source and scan issue, and loaded the matching
complete Wire supplement. In simulated DOM replay both timezones, old
reader made two requests, new reader three, no DOM errors. No physical
device, actual future deployment or source requests were involved.

Compatibility batch: 832 tests passed per timezone (UTC and
America/New_York); doctor ready.

## Latest-state correction (second review)

The explicit partial flag was saved in run history but latest-source
export inferred it from article failure notes only. Both official native
changelog adapters can emit valid cards while rejecting invalid/ambiguous
cards. The two collector replays reproduced the inconsistency without
contacting their real publisher. Persist the actual collector flag in a
nullable, checked source_state column in the same scan transaction;
legacy NULL rows fall back only to exact scanner article diagnostics or
the matching official changelog's exact rejected-card diagnostic.
Explicit complete reads override previous partial notes; successful
recovery restores conditional validators, and later 304 remains unchanged.
Keep the exported field boolean/optional, still part of the unmerged v4
contract. No source schedules, request boundaries or candidate caps changed.
Use “partial content coverage” in the summary and identify the latest
partial response as such instead of a full successful check.

Audit of the 136 real saved attempts found one historical article partial
outcome, no changelog partials and no current partial source. Disposable
migration of the actual old dump at 74bb8be preserved **all original
columns and values** across 136 runs, 481 findings, 116 Watchlist items,
5,712 seen items, 87 historical source rows, 3,356 headlines, 45 guides,
8 catalog observations and 0 authority rows. All 87 new flags were NULL;
save/restore retained them and SQLite quick_check was OK. Public payload
preserved 891 latest + 2,465 older Wire headlines, 481 findings, 116
Watchlist records and 45 guides exactly. Synthetic Bionic + LM Studio
first scan: 2 new headlines, 2 partial reads. Next eligible scan after
fixing the cards: 0 duplicate headlines, 2 complete reads. Four source
requests total. Tests also cover per-source persisted partial→complete→304,
legacy exact-name qualification and explicit complete-state precedence.

Actual generated synthetic snapshots (not manually patched client data)
were replayed in DOM in both timezones: both partial changelogs appeared
in current Needs attention and recorded scan attention, then a complete
read cleared current warnings while retaining historical partials. Two
data fetches, no DOM errors; not physical-device testing.

Latest-state batch: 834 complete tests passed in each timezone, doctor ready.

## Operator and memo visibility

The dashboard and recorded outcome were correct, but the actual CLI replay
of a partial article read displayed plain "ok" in the Actions source table,
with no warning, and the generated memo's confidence section did not name
the affected source. A separate real memo-write failure (a directory at the
target file path) preserved the finding, but the CLI discarded the existing
report_warning. These are three different output surfaces of the same scan,
not new source errors or evidence of production report failure.

Use the existing explicit partial outcome across the scanner return, job
log/summary and memo. Keep the underlying status ok for a partial read;
do not change retry policy or discard usable news. The memo identifies
partially read source names separately from unread/paused sources. A
failed memo write emits a static warning without dumping the exception or
path. The published site still has the saved finding and no broken report
link. No output shape, source configuration or history rewrite.

Synthetic feed replay with one usable item and a deferred article: one Wire
and one Radar item survived; the job summary changed from plain ok to
ok (partial content coverage), Actions received a warning and the memo
named the source. A later eligible complete read yielded zero duplicates
and no stale warning. A skipped check made zero requests and retained the
previous latest-source warning without claiming a new partial read; a
subsequent total failure was classified only as error. The forced local
memo-path write failure left the same finding available in a disposable
site build with both report links empty and a separate static warning.
Three tests failed before the correction, all six now pass; 24 focused
coverage, memo, scheduling and CLI tests passed before the final two
additional cases. No publisher requests, production scan or deployment.
