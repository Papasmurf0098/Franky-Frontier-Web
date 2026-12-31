# Extended recorded-task discovery (2026-12-31)

Issue [#43](https://github.com/Papasmurf0098/Franky-Frontier-Web/issues/43); review-only dashboard change.

## Evidence and scope

Hugging Face's [model task documentation](https://huggingface.co/docs/hub/en/models-tasks) describes catalog task categories. The [official task definition source](https://github.com/huggingface/huggingface.js/blob/main/packages/tasks/src/pipelines.ts) distinguishes sentence similarity, text generation (including text2text-generation), text ranking, text retrieval and feature extraction. A task label is a catalog observation, not measured compatibility, memory fit, licensing or availability. [Sentence similarity](https://huggingface.co/tasks/sentence-similarity) is distinct from [feature extraction](https://huggingface.co/tasks/feature-extraction); generic feature extraction does not establish semantic search or document RAG. [Text generation](https://huggingface.co/tasks/text-generation) does not establish local execution, chat-template support or context limits.

Four separate task leads are exposed in the existing Radar and Wire menus, with combined prospective counts, shareable filters, exact provenance, search/shortlist and comparison evidence:
- Embeddings / semantic similarity: explicit source terms including embedding models and sentence similarity; catalog sentence-similarity only.
- Text retrieval / reranking: explicit terms and exact text-ranking / text-retrieval catalog tags; not automatically document retrieval.
- Text generation: explicit text generation and exact text-generation / text2text-generation tags; image-to-text and video-to-text are not treated as text generation.
- Model serving / inference engines: explicit terms; generic “inference,” runtime names or a model listing do not qualify.

Only known Hugging Face adapter sources and exact model URLs can provide catalog task tags. Historical observations lacking a tag are not enriched by guesswork. A phrase may describe a limitation, comparison, research or a hosted product; it is always labeled a lead. Existing task IDs, saved scores, timestamps, catalog observations and source records stay unchanged. Conditional preflight checks and separate curated workflow references follow the new task groups, not inferred integrations; existing context/availability safeguards apply.

## Verified disposable archive

Replay from scan-state eee35ba7bed8b3f647f97c1da27cb1f07683552c (edition FF-2026-12-30-234946). Normalized retained Wire: 3,380 (861 base + 2,519 optional archive); Radar: 473. Counted exact matches using the shipped JS, not additional publisher requests.

| Task | Radar | Retained Wire |
|---|---:|---:|
| Embeddings / semantic similarity | 3 | 6 |
| Text retrieval / reranking | 0 | 0 |
| Text generation | 1 | 2 |
| Model serving / inference engines | 1 | 5 |

Five Radar task-group matches produce conditional checks and separate workflow references (counts per group, not compatibility or adoption). Reranking is available for future explicit mentions or recorded catalog tags; no existing matches. Examples include SPECTER3, Mistral Multimodal Embed, NVIDIA Dynamo and Cloudflare's inference engine. None verifies an on-device installation. No source scan, live deployment or historical data change.

## Regression tests

New tests cover exact source evidence, negatives and ambiguous tags, provider/URL scope, mutable record cache invalidation, combined Radar/Wire counts and share parsing, displayed and copied evidence, and bounded conditional preflight/workflow mappings. Existing negative catalog test now uses a deliberately invalid suffix; exact valid text-generation tag is positively tested.

Simulated DOM checks on the archived edition in UTC and America/New_York verified all four Radar options, detail guidance and exact document-workflow reference, Wire filter preservation on optional archive loading, matching counts (latest Wire 3/0/1/1; full retained Wire 6/0/2/5), exactly one base request plus one deliberate archive request, no DOM errors. Not physical iPhone, browser-geometry or assistive-technology testing.
