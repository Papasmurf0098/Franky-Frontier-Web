# Robots policy review — 2026-12-31

Review-only response to [issue #40](https://github.com/Papasmurf0098/Franky-Frontier-Web/issues/40).
Research: [RFC 9309 sections 2.2–2.5](https://www.rfc-editor.org/rfc/rfc9309.html).
Python 3.12.16's standard robotparser was reproduced permitting synthetic
wildcard and end-anchored denials and using first-match ordering instead of
the more-specific rule. No actual publisher violation was established.

The replacement is a small stdlib-only policy interpreter; Fetcher retains its
per-origin lock/cache, retry gate, throttling and redirect checks. It handles
wildcard and end-anchor matching, exact case-insensitive agent groups and
merged groups, path plus query and percent normalization. Literal escaped
special characters remain distinct from wildcards, and encoded reserved
separators remain distinct from raw URL separators. Matching uses literal
segments, not backtracking regular expressions. Matching work and request-target size are bounded. An exhaustive small synthetic
pattern oracle compares 7,502 wildcard/anchor decisions against a regex reference.

This is deliberately conservative rather than a claim of full REP conformance:
equivalent longest allow/disallow rules permit, conflicting non-equivalent ties
deny, and disagreeing normalized/escaped specificity rankings must both
permit. Uninterpretable directives, invalid UTF-8 and ambiguous/error
documents fail closed. A complete 200 response is required; 404/410 are
treated as missing, 401/403 deny and 429/5xx retain prior retry behavior.
Unexpected 304, partial responses, inconsistent lengths and oversized bodies
cannot become permission. The body limit is 512 KiB (at least the RFC's
500 KiB minimum); the whole body is required, not a silent truncated prefix.
Existing same-domain restrictions remain stricter than the RFC's redirect
recommendation. No publisher probes, production scan, cadence or state change.

Local test fixture scenarios: wildcard and exact-end denial, longest rule,
equivalent/conflicting ties, named/wildcard group combination, non-rule
extensions, Unicode and escaped octets, >500,000-byte rule tail, incomplete/
oversized/error responses, missing/auth status, bounded wildcard matching,
matching budget exhaustion, and redirects. Each denied target is checked for zero requests.

Disposable build replay from saved scan-state commit
`eee35ba7bed8b3f647f97c1da27cb1f07683552c`: data.json and wire-more.json
compare equal after removing generated_at (861 base headlines, 2,519
supplemental headlines, 473 Radar findings, 115 Watchlist entries, 82 staged
source rows, 33 tool guides). Production files and source history are untouched.

## Persist and restore actual authority gates (2026-12-31)

Review comments 5096375806 (responding-authority persistence) and
5100974237 (restore request gates) were reproduced on loopback servers:
a four-hour Retry-After was lost for a redirected destination in a new
scan after three hours, and another source could redirect around a
saved deadline. The old scanner skipped only the initially configured
source authority.

The fetcher now snapshots all active requested/responding authorities,
including a 3xx Retry-After sender and target. A private
server_retry_authority table retains these boundaries over SQL save/
restore; the existing source-state field remains backward compatible.
Before collection, both valid and malformed known-authority waits are
restored into the fetcher so redirects, robots and article requests
cannot bypass them. Expired valid entries are pruned, longer waits are
preserved, and restored boundaries don't invent an HTTP status. Dashboard
eligibility uses the same persisted authority evidence without exposing
private table rows. No production history was edited and no publisher
was contacted. Requests already in flight cannot be recalled.

Regression coverage: redirected final authority across save/restore and
fresh fetcher, other-source redirect to deferred authority, legacy and
invalid saved waits, partial feed article on a different authority,
exact expiry and public eligibility. Full suites and actual saved-state
build comparisons recorded in PR review notes.

## Diagnose strict-policy coverage failures (2026-12-31)

Natural scheduled run 53007812319 published edition FF-2026-12-31-172352
at 17:23 UTC after a scheduling gap. Its 21 due sources yielded six
successful reads, two unchanged responses and 13 refusals, all reported
with the same generic parser error. All 13 had previously been read or
confirmed unchanged before PR #16. The exact rejection category per
publisher is not recorded; this is not evidence that a feed is allowed.

The parser now emits only fixed, authored refusal diagnoses (invalid
UTF-8, user-agent token, malformed directive, invalid path or percent
escape, unexpected/non-rules document, unrecognized document). No
publisher text, malformed input or decoder exception detail is copied to
public source health. The existing failure cache, per-source retry,
status, redirect checks, rule matching and denial decisions are unchanged.
[RFC 9309 §2.3.1.5](https://www.rfc-editor.org/rfc/rfc9309.html#section-2.3.1.5)
provides parse-error guidance; this project intentionally remains more
conservative when permission is uncertain. No policy bypass, new source
request or production scan was performed.

Tests: eight rejected loopback policy shapes are distinct and cached, each
with zero feed requests; saved source health preserves the safe reason and
omits the source marker. Existing valid/invalid policy and redirect tests
remain unchanged. Next: observe naturally eligible policy checks, not
repeated or forced publisher requests, and investigate the actual category
before proposing any further parser change.
