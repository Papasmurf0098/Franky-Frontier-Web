# Direct news-to-tool guide references (2026-12-31)

## Problem and design

The live merged dashboard has 45 tool guides and broad task/workflow links,
but a concrete story about a tool makes the reader search for that guide
manually. Add small related guide actions where an exact independently
curated guide and recorded reference or product phrase exist. This is a
discovery aid, not an endorsement, integration, compatibility or availability
claim. No new sources, scores, storage, dependencies, or network calls.

- Use the exact HTTPS URL of a unique guide's official or bounded setup
  reference first (no host suffix matching, ignoring query, credentials, or
  guessing from scraped links). If more than one distinct guide shares a URL,
  do not treat it as a unique reference.
- Use a deliberately bounded set of product phrases with Unicode word
  boundaries and literal punctuation; headline before summary, then
  deterministic tie order, at most two guides. Do not match generic
  names, source-generated notes, tool description keywords, or partial words.
  Plain mentions remain labeled as mentions, not identified products.
- An indexed shelf is rebuilt on shelf/guide/reference changes; avoid
  revalidating every reference URL for every individual Wire row. Exclude
  ambiguous exact guide IDs.
- Radar details, compare and copied shortlist show direct guide links
  alongside existing task/workflow references. Wire desk and timeline rows
  plus reading and chosen lists do likewise. Copy contexts account for guide
  evidence changes. Direct links revalidate exact live source identity and
  guide ID on activation; a stale/ambiguous item does not navigate.
- Extend existing workflow visit/return path. Tools opens an exact guide with
  focus; returning to Radar detail restores exact guide link focus, comparison
  preserves selections, Wire preserves scope/search and exact originating link
  focus. If the link is no longer visible, focus the current view heading.
  No automatic full archive request.

## Baseline, tests and evidence

Prior major batch was merged by owner authorization; base main
dd23753b7cf6eec2319f3835a2b3b23368c405c7, 828 local tests and GitHub CI
passed. Live edition generated 07:28 UTC, saved FF-2026-12-31-071652.
Reconstructed 481 Radar, 891 latest Wire, 3356 retained Wire.

Focused tests cover exact URL priority, path/query/host and literal
boundaries, duplicate IDs/shared URLs, source-only evidence, cache updating
after a guide reference mutation, Radar/compare/Wire exact identity
revalidation, copy outputs. Actual saved Diffusers.js announcement matches
its exact publisher setup-reference URL. Simulated DOM round trips use
the actual source/edition, including original Radar detail, retained Wire,
guide focus, search and scope; no physical device or assistive technology
testing. No data or contract change. See PR for full suites and metrics.

Measured reconstructed snapshot: 37 Radar, 69 latest Wire, 87 retained Wire
records have related guide actions. Across retained Wire, 90 bounded guide
links: 74 title mentions, 14 summary mentions and 2 exact guide-reference URL
matches. These are leads only. One local JSDOM/Node pass over all 3356 retained
records evaluated the indexed direct-guide evidence in 701 ms (not physical
device or entire page-render performance). Prior uncached prototype was
abandoned because it repeated reference URL normalization; no comparative
speed claim. Both UTC and America/New_York DOM runs verified the real
Diffusers.js publisher URL, exact Radar detail return/focus, retained Wire
return to the same link with the original query, and two total requests
(one base, one explicit archive) with zero DOM errors.
