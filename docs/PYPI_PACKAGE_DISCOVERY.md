# PyPI package discovery (2026-12-31)

## Why this matters

A local workflow may be affected by a Python package update even when there
is no new language model or GitHub release headline. The current archived
3,356 Wire and 481 Radar records contained no exact `pypi.org/project/mlx/`
or `pypi.org/project/sherpa-onnx/` links. MLX is Apple's numerical framework;
it is distinct from MLX-LM, MLX Audio and individual downloaded models.
sherpa-onnx supports speech recognition and synthesis with separately
acquired model files. Official Python installation guidance documents
macOS ARM64 CPU wheels; do not infer Apple GPU acceleration from that
installation route or pretend the app was installed or tested.

Primary documentation:
- [PyPI project release feeds](https://docs.pypi.org/api/feeds/)
  (project, version, release page; no model availability claim).
- [MLX installation](https://ml-explore.github.io/mlx/build/html/install.html),
  [official repository](https://github.com/ml-explore/mlx), and
  [package history](https://pypi.org/project/mlx/#history). PyPI 0.33.0
  page reports Python >=3.11 and project provenance; check exact version
  platform requirements rather than treating the current page as universal.
- [sherpa-onnx Python installation](https://k2-fsa.github.io/sherpa/onnx/python/install.html),
  [offline file transcription](https://k2-fsa.github.io/sherpa/onnx/tauri/vad-asr-file.html),
  [TTS models and setup](https://k2-fsa.github.io/sherpa/onnx/tts/faq.html)
  and [package history](https://pypi.org/project/sherpa-onnx/#history).
  Check model licensing, supported OS/Python, memory and actual processing
  behavior separately; use voice material with permission.

The project's own strict robots-aware fetcher accepted the two public
RSS URLs (one feed request per project, HTTP 200; no package page requests).
The MLX source returned version 0.33.0 dated Dec 18 and 0.32.5 dated Nov 25;
the latest sherpa-onnx entries were 2.0.4 Dec 9, 2.0.3 Nov 22 and 2.0.2
Nov 19. Five exact release URLs within the 60-day scanner age window;
none was present in the saved Wire or Radar. This is a source-read
audit, not a production scan, confirmed launch or tested hardware fit.
The official MLX-LM and Aider PyPI histories were stale (Oct 16 and
Feb 12 respectively) and faster-whisper's package was older still;
no redundant or quiet source was added in this batch.

## Four matching improvements

1. Two exact project RSS sources, Wire-only, daily cadence, at most three
   numeric-triplet entries each. PyPI is authoritative for package listing
   metadata, not a security guarantee, current installability, model
   release or feature support. Existing sources, request policies and
   history remain unchanged. No per-item fetches, API keys or dependency.
2. Source config binds the exact project, name, and RSS URL; no opting out
   of identity checks, enabling article reads, shortening cadence or
   growing caps. Title must be a bounded three-number version matching
   the exact HTTPS project/version URL including trailing slash with no
   extra query. Preview/local/post releases and mismatches are omitted
   before spending the cap, with a bounded aggregate diagnostic. A
   readable feed containing only previews is still read, and missing
   source dates stay unknown. Stable, scoped summary does not mistake
   changing project-wide boilerplate for new release notes. No yanked
   or platform status inferred from the RSS feed.
3. Existing source-event filter adds a separately labelled **PyPI package
   listings** class, with source dates labelled **Package listed** (unknown
   dates still show capture, not source time). Existing official GitHub
   release and model catalog types stay unchanged. Counts, source/family
   filters and explicit shared views work with the new class; no shape change.
4. In the existing Sources cards, exact name+feed-URL identity opens
   a compact, optional set of primary setup and package-history links
   (two MLX, four speech). Selecting the exact source on Wire surfaces the same references. No automatic navigation or fetch, tool
   installation, inferred compatibility, or implied pipeline. Keep the
   separate pending tool-guide PR unchanged by adding these references
   in Sources first.

Regression proof: synthetic mixed feed per project includes a preview,
title/URL mismatch, different project, and query-bearing URL before three
valid version entries. Before the correction those rows spent the cap.
After correction the three valid rows are stored, no Radar/Watchlist,
two ordinary checks only, and changing generic description produces
no repeat headlines. Preview-only read and missing date cases recover
honestly. UI tests include exact source vs impostor, source-event date
class, counted family/filter combination, share restoration, and
source-link authorization by exact route. No physical-device geometry,
voice quality, model inference or security assessment was performed.

Next: after owner review and a naturally scheduled scanner run, check
both sources' actual GitHub-runner response and saved date evidence;
don't force production requests. Consider incorporating these distinct
packages into the tool shelf after review of #54 to avoid overlapping
guide changes. No merge or publication without user review.

## Saved archive replay

A disposable replica of scan-state 74bb8be was seeded with synthetic RSS
entries carrying exactly the version/link/timestamp metadata observed in
the two allowed feed reads (no live collector requests during replay).
First scan stored **five new package headlines**, two collector calls,
zero new Radar, zero Watchlist, and all 3,356 previously retained Wire
rows, 481 Radar, 116 Watchlist and 45 shelf records remained identical.
Next day's identical replay stored zero new or updated records and
made two collector calls. The 30-day retention cutoff did not remove
existing Wire records on the first replay. The source count goes from
85 to 87, with no additional scan frequency. In simulated browser replay
of generated files in UTC and New York, opening a shared package/all-Wire
view yielded five package listings, the two exact setup panels offered
four and two links respectively, event date labels agreed, one base and
one explicit archive fetch, zero DOM errors. This is simulated DOM
behavior, not actual hardware or device accessibility testing.
