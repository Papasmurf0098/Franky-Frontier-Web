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

## Related-guide discovery and reciprocal navigation (issue #53)

- Radar More filters and Refine Wire now offer **Has related tool guide** and exact
  guide IDs. Only current unique shelf entries with matches (or the selected entry)
  appear. Counts are prospective under the other active filters, including dates,
  search, source, task and the Watchlist/observation toggles. An unavailable or
  ambiguous ID from a saved link stays selected with zero results and a recovery
  path, rather than silently widening the query.
- The version-1 share fragment uses `guide=any` or `guide=id:<exact shelf ID>`.
  Unrecognized syntax is rejected; exact IDs are revalidated against the current
  shelf. Existing routes and filters are unchanged. The refinement chips and Radar
  recovery actions can remove the guide constraint independently.
- A tool's detail shows related-guide counts for all Radar, latest Wire and
  retained Wire (unknown until the matching archive is explicitly loaded).
  These are different from literal news search, an official release feed, or
  publisher announcements. The three links open the exact guide filter; retained
  requests are opt-in. Returning restores the prior tool search/filter/comparison
  and focuses the exact guide link if still available. A new news view deliberately
  replaces its previous filters; it does not promise to return to a stale earlier
  headline after switching scopes.
- Use the same two-reference predicate everywhere, with per-record cached,
  immutable results invalidated by exact URL/headline/summary or shelf/reference
  changes. No feed, scoring, database, schema, source, or production publication
  changes. No browser storage or new dependencies.

### Reconstructed saved edition FF-2026-12-31-071652

- 37/481 Radar, 69/891 latest Wire and 87/3,356 retained Wire records have direct
  guide references (90 total retained links). Tool-specific reciprocal Ollama
  view yields 32 Radar, 11 latest Wire, and 17 retained Wire records. The all-guide
  retained filter produces 87 records, exactly matching the direct-link predicate.
- Local simulated DOM (UTC and America/New_York): exact guide filter, prospective
  counts, share/scope state, return focus, retained count after intentional load,
  unchanged tool comparison, two total fetches (base + explicit archive), zero
  DOM errors. Not actual hardware, screen-reader or physical-device testing.
- One local Node replay with the same actual records: five warm passes of the
  direct-reference predicate across 3,356 retained rows took 665 ms without the
  memo and 157 ms with it; 90 links on both. This is a narrow logic microbenchmark,
  not page-load or iPhone performance.

### Follow-up audit

The saved archive also contains 18 rows from four explicitly mapped official
release sources with no corresponding direct guide link: Bionic Desktop 3 of 3,
Piper 4 of 4, Open Interpreter Rust 6 of 6, and oMLX 5 of 5. Next, verify the
exact configured source and release URL shape against the primary publisher
and consider a distinct, source-scoped evidence type rather than broadening
ambiguous product-word matching. Keep shared publisher announcements separate
and preserve the two-reference bound.

## Source-scoped recorded release evidence

The configured source identity, unique current source configuration, exact HTTPS
release path and unique curated guide must all agree. The 17 mapped channels
have explicit URL rules kept in sync with the source configuration by a test.
The LM Studio and Bionic changelogs are distinct version paths; explicit
stable-only feed routes retain strict version shapes, while ordinary official
release feeds can have recorded prereleases. No version-support or present-day
availability claim follows from the link, and there is no extra publisher
request. Shared publisher coverage and generic words such as Piper remain
insufficient. The ComfyUI old/new repository allowance is supported by the
[official repository move announcement](https://github.com/Comfy-Org/ComfyUI/discussions/11558).
Other crucial primary references: [Bionic recorded version](https://lmstudio.ai/changelog/bionic-v1.2.9),
[Piper recorded version](https://github.com/OHF-Voice/piper1-gpl/releases/tag/v1.9.0),
[Open Interpreter releases](https://github.com/openinterpreter/openinterpreter/releases),
[oMLX releases](https://github.com/jundot/omlx/releases).

Exact guide reference URL has first priority; the matching release channel
then precedes title/summary mentions. If they point to the same guide, the
single reference explicitly records both evidence types. The two-reference
cap remains. The raw URL must already be canonical and cannot contain an
unaccepted tag, extra path, credentials, query, fragment or encoded traversal.
Changes in the current configured source name/URL, duplicate source/guide
identity, or the saved record source invalidate cached evidence.

The existing Radar and Wire guide selectors now support **Exact guide release
evidence**, with the same predicate for prospective counts, matches, active
chips, shared version-1 links (`guide=release`) and export text. This is narrower
than the event-type facet: an official release channel without a valid unique
curated guide/path does not match this filter. Reciprocal guide links pick up
the newly associated records, without an automatic archive request.

Saved edition FF-2026-12-31-071652 replay (3,356 retained, 891 latest, 481 Radar):
87→104 retained records with guide references, 90→108 retained guide links,
69→86 latest records. All 18 previously missing exact product associations
were recovered (17 newly related records; one already had another guide).
All 87 retained rows across the 16 mapped channels present in the archive
have exact source/URL release evidence, including the four target groups:
Bionic 3, Piper 4, Open Interpreter Rust 6, oMLX 5. LLM CLI has no retained
record in this edition. New exact-release filter returns 87 retained, 82 latest,
and 24 saved Radar records. The latter are historical saved findings, not a
claim that currently Wire-only sources are being newly scored.
