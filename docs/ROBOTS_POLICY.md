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
