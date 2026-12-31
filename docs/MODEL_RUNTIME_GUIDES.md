# Model format/runtime discovery and Google release provenance (2026-12-31)

## Evidence and decisions

- [LiteRT-LM overview](https://developers.google.com/edge/litert-lm) and
  [v0.21.0 release](https://github.com/google-ai-edge/LiteRT-LM/releases/tag/v0.21.0)
  describe compatible local model runtimes and Python 3.11+ wheels.
  [Installation](https://developers.google.com/edge/litert-lm/cli/installation)
  is older and says Python 3.10+; the newer release-specific requirement takes
  precedence. [CLI](https://developers.google.com/edge/litert-lm/cli/usage)
  covers .litertlm models, GPU/CPU support and optional tool presets.
  [Server documentation](https://developers.google.com/edge/litert-lm/cli/openai_server)
  documents default 0.0.0.0 port 9379, supported chat/embedding requests,
  and explicit localhost binding. Do not infer that authentication is enabled
  or that arbitrary clients will work; bind locally, verify controls and use
  non-sensitive synthetic examples. No actual server installed or run.
- [Gallery Android release 1.0.25 assets](https://github.com/google-ai-edge/gallery/releases/expanded_assets/1.0.25)
  contain seven APKs plus source archives. The [independent iOS listing](https://apps.apple.com/us/app/google-ai-edge-gallery/id6749645337)
  reports 1.0.19 Dec 17, 2026 (1.0.18 Dec 8), while [GitHub](https://github.com/google-ai-edge/gallery/releases)
  reports 1.0.25 Dec 17 and 1.0.24 Dec 8. Don't infer Apple versions from APKs;
  the listing also discloses possible analytics/diagnostics despite local
  model inference. The [Gemma deployment guide](https://github.com/google-gemma/docs/blob/main/docs/deployment/ai-edge-gallery.md)
  supports custom .litertlm weights; Gallery is an app, not a required server
  client for LiteRT-LM.
- **Source admission blocked:** the current strict project fetcher returned
  "robots.txt could not be interpreted safely" when checking both
  https://github.com/google-ai-edge/gallery/releases.atom and
  https://github.com/google-ai-edge/LiteRT-LM/releases.atom (one attempt per
  candidate, shared Fetcher). No feed bodies captured, no parser replays or
  new configured channels, no bypass, retry override or scraping alternate
  endpoints. Existing sources and production scan state untouched. Manual
  publisher documentation remains available. Reconsider only after a normal
  robots-respecting check can establish allowed access.
- Explicit format/runtime discovery: [Ollama GGUF import](https://docs.ollama.com/import),
  [LM Studio GGUF and MLX](https://lmstudio.ai/docs/app), [PocketPal GGUF](https://github.com/a-ghorbani/pocketpal-ai),
  [llama.cpp](https://github.com/ggml-org/llama.cpp), [Jan MLX](https://docs.jan.ai/desktop/local-engine/mlx),
  [oMLX](https://github.com/jundot/omlx), [MLX-LM](https://github.com/ml-explore/mlx-lm),
  [MLX-VLM](https://github.com/Neywa-Labs/mlx-vlm), [MLX Audio](https://github.com/Neywa-Labs/mlx-audio),
  [Locally AI](https://apps.apple.com/us/app/locally-ai-by-lm-studio/id6741426692).
  Curated exact setup labels for GGUF, MLX-compatible models and .litertlm;
  not interchangeable formats, exhaustive coverage, model-specific support
  or tested compatibility. Do not tag remote control clients or external
  inference clients just because they mention a model family.

## Acceptance

- Add a distinct LiteRT-LM guide, four official setup references, model
  serving workflow and exact-name news search.
- Correct Gallery's release provenance, direct iOS listing and privacy caveat.
- Three explicit setup filters reusable with current workflow/query/deep links,
  with no new schema or automatic compatibility inference.
- Link Gallery and LiteRT-LM as app/runtime, not network integration or release
  channel; distinguish in compare and checklist; ambiguous IDs fail closed.
- No scanner/source changes; full suites and archived DOM verification in PR.

Reconstructed saved edition FF-2026-12-30-234946: 41 guides and 65 setup
references, 85 sources unchanged. Five GGUF, seven MLX and two .litertlm
curated labels (some overlap). UTC and America/New_York DOM replays each
showed exactly one mobile guide for each format/runtime filter, retained the
.litertlm filter while opening the related runtime guide, checked both
version numbers, localhost binding, checklist and no implied tracked release.
One initial data request, zero DOM errors in each zone. No physical device,
model runtime, server, benchmark, layout or assistive technology test.
