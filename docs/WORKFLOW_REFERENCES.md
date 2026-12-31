# Task-to-workflow references — Dec 31 review

Follow-up [#42](https://github.com/Papasmurf0098/Franky-Frontier-Web/issues/42)
to the practical-guidance work (#41). The existing scanner records exact
task mentions and scoped catalog tags, and the tools shelf already has
curated workflows. The missing step was a direct, honest connection between
the evidence and that shelf, not another screen or new compatibility claim.

- Map TTS to narration; ASR to transcription; RAG/document parsing to document
  research; coding agents to the agent workflow; image/video generation to
  visual generation. General vision has no dedicated matching workflow;
  leave it unlinked. Broad keyword themes are not sufficient.
- Deduplicate, cap at two references per finding, and show only groups with
  at least one exact, uniquely retained guide. Known context or explicit
  availability uncertainty does not get an actionable reference. A link is
  a separate curated reference, not evidence that its tools work with the
  recorded finding, its provider, or the user's hardware.
- Add reference actions in detail and comparison views, not crowded cards;
  copied notes carry the same links. Existing versioned tool-view fragments
  are independently shareable and strip the current query and unrelated fragment,
  without including the user's search.
- Ordinary same-window navigation validates the live exact finding identity,
  edition (for a modal), comparison membership and current shelf. Modified
  clicks can open the independent reference view in another tab. A transient
  return action uses the previous **bare** route so a stale historical shared
  hash cannot reset active filters. It reopens only a uniquely retained
  finding, or focuses the original comparison reference. Guide/evidence
  changes and missing or ambiguous findings are handled explicitly. The
  explicit return action preserves Radar/Wire filters and selections; no
  additional local/device storage. Deliberate navigation away clears the
  transient return action. No guaranteed preservation across full reloads
  or unrelated browser history navigation.

## Verification

Existing actual archived scan-state eee35ba7 staged build: 473 Radar findings;
24 receive 25 exact workflow references (the previous audit predicted the
same). In JSDOM in UTC and America/New_York, the saved Phonon speech-synthesis
lead opened 5 narration guides from both detail and comparison, then returned
with the original search, task filter, layout, sort and comparison selection
unchanged. Focus moved to tool filters, back to the original detail opener after closing,
and back to its comparison reference; removing
that link during comparison rerender focused the comparison heading. The copied
selection included the exact absolute workflow URL.
A stale opened finding could not navigate through its old action, and a
synthetically removed finding returned to the previous view without opening
a false replacement. One base data request and zero archive requests/errors.
This is DOM simulation, not a physical phone or geometry test.

Disposable builds of the same archived state produced equal data.json and
wire-more.json after excluding generated_at; no data, source rules, scanner
cadence, source requests, production scan or deployment changed.
