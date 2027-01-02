# HF-02: publication contracts and comparable evidence

These contracts are metadata projections of AOBench, not a second scoring engine.
The six public models in `aobench.hub.contracts` expose JSON Schema through
`model_json_schema()` and validate using `model_validate_json()`.
Use both structural and model validation: JSON Schema alone cannot establish equality
of two task sets or verify external evidence.

| Contract | Purpose |
|---|---|
| HubTaskRecord | Approved dev/lite metadata, no gold, query or snapshot payload |
| HubDatasetReleaseManifest | Corpus revision, exact task-set digest, environment and file digests, export revision |
| HubScoreEvidence | Exact model identity, adapter/backend/provider, run IDs, scoring protocol, evidence hashes and status |
| HubLeaderboardEntry | Existing score values, nulls and per-run/per-task hard-fail flags |
| HubLeaderboardSnapshot | One comparable, maintainer-verified cohort |
| HubTraceReleaseMetadata | Trace digest and references to consent/redaction review, not trace contents |

## Identity and publication

Schema version `1.0.0` is distinct from AOBench version and the pinned corpus Git SHA.
All hash inputs are the exact UTF-8 JSON bytes produced by `canonical_bytes`:
sorted object keys, compact separators, no terminal newline, no non-finite values.
Task and run identifier sets are sorted and duplicates rejected. File and environment
hashes are SHA-256 of the actual source files/manifest bytes, supplied by the caller.
For example, `digest(["DEMO_000", "DEMO_001"])` is the task-set digest, not a hash
of the count 2. `content_bytes()` excludes audit timestamps from the fingerprint;
the complete serialized record retains them. Snapshot entry order is canonicalized.
The timestamp-bearing envelope is not itself promised byte-identical.
Rebuilds must use the same bytes, not silently round or normalize changed data.

HF-01's explicit, reviewed allowlist and frozen locked-ID denylist must be passed to
`CorpusIdentity.validate_public_scope` before export or publication. The schema
forbids a test split and extra fields but cannot infer membership from a task ID.
Do not export gold, evidence references, private prompts, unreviewed traces or
shared snapshots. Digests do not confer consent, rights or publication approval.
The exporter/verifier must recompute actual file hashes and check scope at ingestion.

## Score provenance and ranking

Compare by fingerprint of the full `ComparisonKey`: corpus version and commit,
exact task set and environment manifests, profile digest and per-task profile
mapping, scoring engine revision/path, split, pinned judge configuration/model,
run count, reliability k, and run-protocol digest (thresholds, seed policy, budgets).
For instance a 67-task historical row and a 69-task row are separate cohorts;
even two 69-task sets with one substituted ID are incompatible. The existing
[leaderboard](../../leaderboard.md) already reports community results scoped to
different corpus sizes. Their arithmetic score difference is not a like-for-like
model comparison. Group candidate
rows with `group_comparable`, then validate a `HubLeaderboardSnapshot` before ranking.

`submitted`, `locally_validated`, `maintainer_verified`, `rejected`, and
`historical_noncomparable` are internal workflow states, not HF verification.
A human-reviewed evidence digest and successful checks are required for a ranked row;
the data model cannot authenticate the reviewer or a provider's claim of immutable
revision. A moving alias must be labelled `mutable_alias` (or `unknown` if uncertain)
and cannot qualify for ranking. A provider revision must have external evidence of
a pinned snapshot; a local digest identifies model bytes. The ingestion gate, not
this schema, verifies those claims. Do not show a cryptographic HF badge without
an actual supported HF verifyToken.

## Metrics: preserve missingness

Use the existing result and CLEAR report implementations; never recalculate scores in
the Hub. Seven dimension keys are derived from `DIMENSION_NAMES`; values are in [0,1]
or null. Aggregate is the profile-weighted task score, E is mean partial completion
when available (otherwise outcome), CuP is completion under policy, and A is
engagement-aware governance, not the legacy binary RBAC fraction. Zero-tool
Assurance and engaged governance are null. R is measured pass^k, not a
fallback pass^1 when k runs were unavailable. Hard-fail flags cover each run and task;
false means observed no hard fail, not missing. Incomplete runs belong outside rankings.

C_norm and L_norm are inverted min-max normalization of comparable measured cost
and latency within the exact model cohort; they are undefined without at least two
measurements. Their cohort digest is the hash of the sorted evidence fingerprints
of the snapshot. Changing the membership requires new normalization by the existing
authoritative reporting path. Raw cost/latency of zero is different from unknown.
CLEAR combines five axes, using CuP for E when available; if any is unknown,
the composite is null. No new scoring formula is implemented here.

Example (illustrative metric fragment, not a real leaderboard result):
```json
{"E":0.5,"cup":0.5,"A":null,"governance_eng":null,"engagement_rate":0.0,
 "R":null,"mean_cost_usd":0.0,"mean_latency_s":null,"C_norm":null,
 "L_norm":null,"clear_score":null}
```
Changing A to 1 or C_norm to 0 without a cohort is invalid.
See `tests/unit/test_hf_contracts.py` for six full illustrative JSON records and
rejection fixtures (missing provenance, mixed cohort, invalid scores, invented
verification status, duplicate IDs, unauthorized task). They are not real scores.

## Evolution

Current readers accept exactly schema version 1.0.0; unsupported versions fail
closed. Patch releases clarify or correct the contract without changing its
semantics; additive optional compatible fields require a minor version; removed,
renamed or semantically changed fields require a major version. Introduce explicit
validated migration/readers for each newly supported version, retaining original
artifact bytes, hashes and provenance. A schema migration never makes historical
scores comparable by itself. No published results, corpus, CLI or scoring changed.
