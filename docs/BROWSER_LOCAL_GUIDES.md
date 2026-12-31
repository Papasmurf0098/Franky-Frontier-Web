# Browser-local AI discovery (2026-12-31)

## Audit and evidence

Franky remains a static read-only news dashboard: none of these engines,
packages, model weights, browser storage or cloud fallback is introduced into
Franky itself. The guides describe external tools as starting points.

- [Chrome requirements](https://developer.chrome.com/docs/ai/get-started)
  and [API status](https://developer.chrome.com/docs/ai/built-in-apis),
  updated Dec 2, document browser-managed expert/foundation models.
  Foundation APIs require eligible desktop/laptop Chrome (macOS 13+, 22 GB
  profile volume free, >4 GB VRAM or 16 GB RAM and four cores), not iOS or
  Android. Android expert language/translation APIs have distinct versions.
  Initial unmetered download, possible model eviction and per-API
  availability() checks matter. Status table and prose differ for Prompt
  API, so do not assert universal stable availability. Cloud fallbacks are
  separate, not proof of local inference.
- [WebLLM docs](https://webllm.mlc.ai/docs/) and
  [model loading](https://webllm.mlc.ai/docs/user/basic_usage.html)
  document a WebGPU MLC model engine with OpenAI-style JS calls, not a server.
  [Resumable generation](https://webllm.mlc.ai/docs/user/resumable_generation.html)
  is opt-in and journals full text in unencrypted same-origin OPFS, with
  retention/deletion, matching-model and quota caveats. No automatic
  persistence or loss-proof claim. Initial model loading may be large.
- [Transformers.js](https://huggingface.co/docs/transformers.js/index)
  describes local ONNX task pipelines and server-side Node use.
  [Custom resource configuration](https://huggingface.co/docs/transformers.js/custom_usage)
  documents default remote model/WASM hosting and disabling remote models
  with local model/WASM paths. [WebGPU guide](https://huggingface.co/docs/transformers.js/guides/webgpu)
  and [env](https://huggingface.co/docs/transformers.js/api/env) require version
  and actual browser checks. [ONNX Runtime Web](https://onnxruntime.ai/docs/get-started/with-javascript/web.html)
  is a lower-level engine; its documented support table distinguishes WASM
  on Safari/iOS from WebGPU support, with experimental providers. Neither
  model format nor browser availability is a device compatibility guarantee.
- Actual archived Radar included [Hugging Face Diffusers.js launch](https://huggingface.co/blog/diffusersjs)
  and a community browser/WebGPU project. The official Dec15 post identifies
  a preview with supported models, multi-GB initial downloads and model
  availability checks; [repository](https://github.com/huggingface/diffusers.js)
  describes pipeline disposal. Keep standard browser safety settings;
  publisher benchmarking is on an M4 Max, single denoising step (not
  M1 Max/phone or end-to-end measured performance).
- Browser-local news evidence: exact local/in-browser inference and
  browser-via-WebGPU phrases only. Mere WebGPU, ONNX, an AI website,
  browser-based canvas, or generated notes do not establish local inference.
  News references remain leads, not compatibility claims; community flags,
  discussions and availability caveats remain intact.

## Acceptance

1. Four new guides plus more useful Transformers.js guide. Exact product
   news searches; separate preview status and actual data/storage boundaries.
2. Ninth workflow: browser-local AI, five explicit roles plus Diffusers.js
   in existing visual workflow. Exact ONNX / MLC / browser-managed filters
   and share state; no phone-label inference.
3. Explicit Transformers.js / ONNX Runtime Web app/runtime relationship
   in guide, comparison and checklist; not a required network integration.
4. Browser-local task group, preflight, reciprocal workflow/news links;
   source-only evidence, exclude generated guidance, count and share exact
   saved matches. No score or source changes.
5. Focused test red/green, complete offline test suites, actual archived
   dataset/DOM replays. No external package or model download, no actual
   runtime or physical-device validation. Primary-source URLs are references
   rather than new scanner sources; previous unsafe robots results not retried.

Actual natural saved edition FF-2026-12-31-065654 (not a forced run)
reconstructed into disposable output. Both UTC and America/New_York DOM
replays verified 45 guides, 76 setup references, five browser cards,
2 ONNX / 1 MLC / 1 browser-managed match, explicit relation in workflow
checklist, 2 Radar / 0 latest Wire / 2 retained Wire browser-local task
mentions, and deliberate retained-news navigation (one base and one full
archive request, zero DOM errors). The two Radar mentions include a
publisher announcement and a community project, not two tested products.
No physical browser/device, GPU, native model or screen reader test.
