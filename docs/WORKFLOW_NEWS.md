# Workflow-to-news discovery (2026-12-31)

[Issue #44](https://github.com/Papasmurf0098/Franky-Frontier-Web/issues/44). Reciprocal path for the existing curated reference workflows, using the same exact recorded task evidence as finding-to-guide references and existing Radar/Wire filters. No additional source requests, new catalog, inferred compatibility, external navigation, or historic score change.

A compact collapsed section in the workflow shelf displays exact per-task Radar and latest Wire counts and a retained Wire count only if already loaded. An explicit “Load retained Wire (count unknown)” link is available otherwise. A zero known count is plain text, not a misleading link. An explicit retained link is the only path here that requests the optional archive. Counts ignore prior headline filters and tool filters; groups may overlap. Each task uses the existing share route and does not imply every tool in the workflow supports the task. The section states that opening a view replaces its headline filters; current tool query, workflow, access filter and comparisons are kept. Modified clicks open the independent share route without promising local return context.

Normal same-tab clicks revalidate the current workflow, task and count, open the exact news view, and offer a return next to that view's controls. Explicit return preserves shelf filters and comparison identity, restores a prior finding-to-workflow visit when applicable, and focuses the exact originating link (or an available summary/filter). Deliberate navigation elsewhere clears the temporary return record. No saved browser/device storage or history reconstruction is implied. If the selected result disappears, no wrong task or guide is substituted.

## Replay evidence

State eee35ba7bed8b3f647f97c1da27cb1f07683552c, 473 Radar, 861 latest Wire and 3,380 retained Wire records. Distinct record union counts (individual task buttons may overlap):

| Workflow | Radar | Latest Wire | Retained Wire | Curated guides |
| --- | ---: | ---: | ---: | ---: |
| Narration | 4 | 2 | 5 | 5 |
| Transcription | 7 | 3 | 24 | 3 |
| Documents | 6 | 5 | 13 | 4 |
| Agents | 11 | 21 | 73 | 8 |
| Model serving | 2 | 1 | 7 | 6 |
| Visual | 2 | 2 | 16 | 2 |

Model-serving text generation: 1 Radar, 1 latest Wire, 2 retained; serving engines: 1 Radar, 1 latest Wire, 5 retained. A headline may be in more than one task group. The union above is from the exact source-data audit, not estimated at-home utility.

## Verification

Four regression tests: exact source-only counts and workflow scoping; valid routes and zero/unknown behavior; current-view revalidation and preservation of tool selection; transient navigation and nesting. Archived-edition simulated DOM in both UTC and America/New_York verified Radar, latest Wire and deliberate retained Wire round trips, previous shelf search and two compared tool identities preserved, correct focus and counts, no archive until explicit request, one base and one archive request, zero DOM errors. This is DOM simulation, not physical-device, geometry or VoiceOver testing.

Nested finding -> workflow -> news -> workflow -> original finding also passed in the same archived DOM harness in both timezones, with exact original finding ID restored; the same explicit archive request was the only supplemental network request.
