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
