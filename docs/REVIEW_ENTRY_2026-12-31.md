# Franky Frontier review entry point

This is a concise review entry point for the pinned PR #6 revision containing this file, with the eight other exact heads below. The development branches remain unmerged, so the public Pages UI is unchanged; the separate scheduled news data publication may change independently. Do not mistake the integrated local proof for production or CI.

## What can be reviewed in the integrated candidate

- Radar: exact source/type/device/runtime/task/priority/context filters, preserved search, clearly marked unverified capability leads, comparison of up to three findings, copying and exact share links.
- Wire: latest headlines fast, optional retained archive, exact task and source filters, chosen reading list, scan catch-up and first-capture vs published/observed dates.
- Tools: curated 37 guides and 51 setup references, precise model vs runtime/agent and local-vs-remote distinctions, workflows, comparisons and explicit links to documented source releases. New Bionic phone-controller guide differs from remote host and the phone's limited standalone chat options.
- Sources: 84 configured sources in this review candidate, status/eligibility and retained coverage, bounded official release and announcement tracking; no forced scans. News scanner delay tracked separately in #35.
- Scanner: bounded freshness recovery, state recovery and run identity, strict date/link/robots validation, retry-after rules and dedup ownership. No historical reconstruction or inferred on-device compatibility.

## Suggested short walkthrough

1. Open Radar and choose a task such as speech synthesis; verify prospective counts, exact source provenance and follow conditional tool guides. Scroll to Tools from ordinary Radar or Watchlist navigation and open a workflow news link. Return to the workflow.
2. Open Wire latest, choose a task, explicitly request full archive, copy the view before archive completion, and open the saved link. Verify scope is full; cancel or stay latest as desired. Choose two headlines and copy them, with focus moving to another field before a rejected clipboard access. Manual text should be offered without stealing focus.
3. Browse Remote agent control. Phone filter should show Bionic for iOS; remote host filter shows the desktop app and compatible llmster. Open a related guide and shared announcements. Distinct LM Studio stable changelog has version/build date provenance.
4. Open Sources and inspect check eligibility and exact retained counts. Do not force a production scan from the review.

## Exact review order and dependencies

1. [#7](https://github.com/Papasmurf0098/Franky-Frontier-Web/pull/7) at [9a4b8a1](https://github.com/Papasmurf0098/Franky-Frontier-Web/commit/9a4b8a17977eab9a7d24976a862553f65540fe9a)
2. [#5](https://github.com/Papasmurf0098/Franky-Frontier-Web/pull/5) at [fae0e57](https://github.com/Papasmurf0098/Franky-Frontier-Web/commit/fae0e57aff11734fdfd1b99044e53495b5fbf6cc)
3. [#8](https://github.com/Papasmurf0098/Franky-Frontier-Web/pull/8) at [dd83410](https://github.com/Papasmurf0098/Franky-Frontier-Web/commit/dd83410acc6bee7b5175d51375bf16c4491f0958)
4. [#9](https://github.com/Papasmurf0098/Franky-Frontier-Web/pull/9) at [690d83e](https://github.com/Papasmurf0098/Franky-Frontier-Web/commit/690d83e45ec39bef41b248dc475f5175d35618ae), depends on #5.
5. [#12](https://github.com/Papasmurf0098/Franky-Frontier-Web/pull/12) at [fd0538a](https://github.com/Papasmurf0098/Franky-Frontier-Web/commit/fd0538a3ded56013aa9f7b55e0500b991cd0426f)
6. [#14](https://github.com/Papasmurf0098/Franky-Frontier-Web/pull/14) at [3dec42b](https://github.com/Papasmurf0098/Franky-Frontier-Web/commit/3dec42bfa548a541748af67eabb67b42d1603f69), depends on #9.
7. [#16](https://github.com/Papasmurf0098/Franky-Frontier-Web/pull/16) at [cfc74d2](https://github.com/Papasmurf0098/Franky-Frontier-Web/commit/cfc74d271293e8ef9ac4847f99f8d0a9c8d84e2b), depends on #8 and #14.
8. [#18](https://github.com/Papasmurf0098/Franky-Frontier-Web/pull/18) at [9b10d29](https://github.com/Papasmurf0098/Franky-Frontier-Web/commit/9b10d29ed1bd773706e4c03026f92eebcb058ea3), depends on #5.
9. [#6](https://github.com/Papasmurf0098/Franky-Frontier-Web/pull/6), use the pinned commit link in the PR description for this file; source-guides depend on #14 and integrated source metadata.

Use a disposable checkout and existing documented commands for python3 -m franky doctor, full suite per UTC and America/New_York, and a disposable build from authorized retained SQL. Never pass --force or deploy while reviewing. Existing [PR #7 validator](https://github.com/Papasmurf0098/Franky-Frontier-Web/actions/runs/52701501205) succeeded, but no exact-head #6/#14 PR CI result was returned by the connector at last check. The pinned PR description contains verified local test counts and integrated tree proof. Device/VoiceOver/model-fit and production publication remain unverified for the review branches. Review before any main merge.
