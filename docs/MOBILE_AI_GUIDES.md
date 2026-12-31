# Mobile AI workflow and remote-model evidence (2026-12-31)

## Problem and scope

The existing Bionic phone guide was a remote agent controller, not a general
on-device AI guide. The tool shelf had 37 guides and seven workflows, but no
coherent mobile workflow comparing independent local chat, voice capture,
image generation, local workspaces and remote computer control. Add three
evidence-backed guides and a curated role filter (not a recommendation to
install everything or a tested multi-tool pipeline). Extend the existing
transcription workflow; preserve connections, search, comparison, checklist
and URL state. Remote model inference is a separate relationship from local
connections and remote agent control. No scanner, schema, new source, storage
or production change.

## Primary evidence checked

- [Locally AI listing](https://apps.apple.com/us/app/locally-ai-by-lm-studio/id6741426692)
  names MLX local chat/image capabilities, iPhone/iPad and Mac availability.
  [LM Link in Locally](https://lmstudio.ai/docs/lmlink/lmlink-in-locally) specifies
  same-account sign-in, Internet to establish the encrypted link, possible
  background disconnect and an LM Studio desktop host rather than another
  Locally app. Link the optional remote model access only to the documented
  LM Studio guide. Use the shared LM Studio announcement channel separately
  from exact release tracking.
- [Google AI Edge Gallery README](https://github.com/google-ai-edge/gallery/blob/main/README.md)
  documents Android 12+, iOS 17+, downloads, model benchmark and capabilities
  that vary across demos/devices. [Google's speech guide](https://developers.googleblog.com/on-device-speech-recognition-and-text-to-speech-in-google-ai-edge-gallery/)
  and [macOS launch](https://developers.googleblog.com/bringing-gemma-4-12b-to-your-laptop-unlocking-local-agentic-workflows-with-google-ai-edge/)
  distinguish local demos and permissions. Do not infer iOS version from an
  Android APK release. No new release source in this batch.
- [Eloquent US listing](https://apps.apple.com/us/app/google-ai-edge-eloquent/id6756505519)
  specifies iOS/iPadOS 16+, original text copy, media import and optional
  cloud features/account-derived dictionary. The separate Mac application
  was announced by Google on June 3 with hotkey dictation and voice editing.
  The automatic rewrite is not a faithful transcript guarantee; preserve
  original text and review it against the recording when fidelity matters.
  No claim of tested accuracy, hardware fit, phone keyboard integration or
  unrestricted offline operation.

## Acceptance criteria and validation

- Seven exact mobile workflow roles, distinct on-device/remote model/remote
  agent labels, duplicate IDs fail closed.
- Share/filter by explicit remote-model access; exact relationship labels
  survive guide, comparison and checklist; no unrelated inferred connections.
- Three new tool guides with nine official setup references; searchable
  exact product names; Eloquent within audio-to-text; Locally publisher
  announcements not mislabeled release tracking.
- Existing source data untouched; static schema-compatible output.
- Focused tests were red before implementation; 27 focused tests passed
  after the change. See PR for complete integrated and standalone suites.
- Next: audit Gallery release feed platform scope before considering adding
  a bounded source; no assumption that Android APK corresponds to iOS or Mac.

Reconstructed actual saved edition FF-2026-12-30-234946 in disposable output:
861 latest Wire, 473 Radar, 115 Watchlist, 85 configured sources, 40 guides and
60 setup references. Both UTC and America/New_York browser-DOM replays started
from the phone workflow deep link, rendered all seven guide cards, switched
to the explicit remote-model filter (one guide), copied the correct remote
model relationship into the checklist, and linked directly to LM Studio with
only incompatible filters cleared. One base data request and zero DOM errors
per replay. No real mobile device, latency, geometry, VoiceOver, model execution
or actual remote connection tested.
