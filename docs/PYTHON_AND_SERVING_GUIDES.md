# Coding clients, Python model experiments, and Apple Silicon serving

## Why

The prior saved edition contained three official release channels without a
curated guide: Claude Code (20 retained records), Python Transformers (5) and
vLLM (3 repository records). A title or brand alone does not establish model
location, supported hardware or exact component ownership. The app now provides
four distinct guides, eleven new validated setup references, three exact
recorded release-channel mappings, a Python model-experiment workflow lens,
and two explicit access/runtime labels. It makes no new publisher request.

## Evidence and design

- [Claude Code overview](https://code.claude.com/docs/en/overview),
  [advanced setup](https://code.claude.com/docs/en/setup) and [Bash sandboxing](https://code.claude.com/docs/en/sandboxing):
  the coding client operates on permitted files and commands, while the
  documented model-provider access is hosted and may cost money. The free
  claude.ai plan does not include Claude Code. Agent permissions and Bash
  sandboxing are separate controls. The guide is not in the local-model or
  local coding workflow filter; the Claude chat guide remains distinct.
- [Transformers installation and offline setup](https://huggingface.co/docs/transformers/installation),
  [Apple Silicon MPS](https://huggingface.co/docs/transformers/main/apple_silicon),
  [model loading/custom code](https://huggingface.co/docs/transformers/models):
  Python Transformers supports documented PyTorch MPS execution, unlike the
  JavaScript library's ONNX runtime. Local weights/cache and remote-code trust
  require explicit choices. Preserve the existing ONNX Runtime Web relation
  on Transformers.js while adding the reciprocal distinct Python guide.
- [vLLM install matrix](https://docs.vllm.ai/en/stable/getting_started/installation/index.html),
  [GPU installation](https://docs.vllm.ai/en/stable/getting_started/installation/gpu/)
  and [quickstart](https://docs.vllm.ai/en/stable/getting_started/quickstart/):
  core vLLM is a multi-platform inference/serving engine; Apple Silicon uses
  a separate community-maintained hardware plugin. [vLLM Metal](https://docs.vllm.ai/projects/vllm-metal/en/stable/)
  [installation](https://docs.vllm.ai/projects/vllm-metal/en/stable/installation/)
  specifies Apple Silicon, macOS 15+, supported environment/wheel versions and
  stable/development selections; [supported models](https://docs.vllm.ai/projects/vllm-metal/en/stable/supported_models/)
  distinguishes supported checkpoint families and limited multimodal features.
  No core release is automatically a Metal plugin release, and no M1 Max fit,
  speed, security, offline or model-quality guarantee follows.
- [vllm-proto 0.7.0](https://github.com/vllm-project/vllm/releases/tag/proto-v0.7.0)
  is a separate package on the official vLLM repository release channel. Keep
  it in the Wire; do not treat it as vLLM core version evidence. Exact core
  release evidence requires the configured official channel and canonical
  `v<major>.<minor>.<patch>` tag. The vLLM card preserves the full source channel
  and adds the exact core count, exact most recent recorded core release
  and an optional exact retained-release route with return focus. Retained
  exact count is unknown until loaded, even when the broader source count is
  known. No change to scanner inputs or history.

The Python workflow contains four exact roles (Hugging Face model cards,
Transformers Python, MLX-LM and MLX-VLM); the local serving workflow adds core
vLLM and its separate Metal plugin. The new hosted-provider and PyTorch MPS
labels are exact curated metadata, not assertions about a device. Multiple
related guides can appear in tool details, comparisons and explicit checklist
exports without removing the existing primary relation.

## Disposable replay: FF-2026-12-31-071652

- 49 guides (45 before), 87 setup references (76 before), 85 unchanged sources.
- 104→164 retained records with direct guide evidence; 108→169 retained guide
  links; 86→117 latest Wire records; 37→41 historical saved Radar records.
- Exact recorded guide release evidence 87→114 in retained Wire, including
  20 Claude Code, 5 Python Transformers and 2 vLLM core releases. The third
  vLLM source record is vllm-proto; it remains available in the full Wire
  channel and does not match core-release evidence. No vLLM Metal release
  source is mapped or implied.
- Actual reconstructed tool-specific related evidence: Claude Code 54
  retained/27 latest/7 Radar, Transformers Python 5/3/0, vLLM core 2/2/0,
  vLLM Metal 0/0/0. These are recorded leads, not model performance.
- Simulated DOM UTC and America/New_York: Python lens four exact guides, MPS
  filter one; Transformers.js retains ONNX and Python reference actions.
  vLLM exact retained route matches two core records; source channel total
  three; exact count unknown before explicit archive load, then two; return
  focuses exact core release link, two fetches (base plus explicit archive),
  zero DOM errors. Not physical device, real browser geometry, hardware or
  installed-model testing.

No dependency, scanner source, history, scoring, browser storage, data schema
or publication changes. Keep this branch for owner review.
