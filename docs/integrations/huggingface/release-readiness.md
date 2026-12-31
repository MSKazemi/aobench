# HF-01 release readiness: corpus and evidence scope

This is the first, read-only audit for [#97](https://github.com/MSKazemi/aobench/issues/97), not a
release approval, dataset exporter, or historical score correction.

## Reproduce

From the audited checkout:

```bash
uv run aobench validate benchmark
uv run python scripts/check_facts.py
uv run python scripts/audit_release_scope.py > /tmp/aobench-internal-audit.json
uv run python -m pytest tests/scripts/test_audit_release_scope.py
```

The internal JSON inventory includes task ID, declared split, environment, role,
category, profile, relative artifact path, shared-environment flag and holds; it contains **no task text,
gold answers, tool arguments, or snapshot data**. Do not upload that inventory:
it includes locked-test IDs. The audit checks agreement with the committed frozen test-ID list and
rejects duplicate/mismatched IDs, unexpected splits, missing environment references
and canonical count drift. An explicit `--approved-ids` JSON list produces only a
metadata plan for eligible dev tasks; held or unknown IDs cause the whole operation
to fail. The plan itself grants no publication authorization.

## Snapshot findings

Audited base commit `c8da50339f51c83a73dc8fe1a6fd9027434bf7d9` (v0.4.1 metadata); review follow-up checked upstream `1174257440e4c5061d4f171a3a8c6a5af335eddf`.

| Check | Finding |
|---|---|
| Corpus | 90 tasks: 69 dev, 21 locked test; 29 environments; 82 synthetic and 8 M100-prefixed tasks. |
| Dev readiness | 63 ready, 4 partial, 2 blocked. |
| Unresolved [#63](https://github.com/MSKazemi/aobench/issues/63) | `AIOPS_USR_001` and `PERF_USR_001` return permission denied for their nominal own-job requests in the mock snapshot. |
| Unknown families [#74](https://github.com/MSKazemi/aobench/issues/74) | 8 dev tasks still reference unimplemented tool families. No test task payload or IDs are published here. |
| [#75](https://github.com/MSKazemi/aobench/issues/75) | Closed. Current changelog describes blocked-task runner protection; retain historical version scopes. |
| [#91](https://github.com/MSKazemi/aobench/issues/91) | Unknown-family denial classification remains unresolved; merged [#120](https://github.com/MSKazemi/aobench/pull/120) now reports raised tasks separately. Do not reinterpret prior results. |
| Shared snapshots | 9 environments occur in both splits. Whole environment exports can expose held-out evidence; this audit exports no environment payload. |

Holds overlap. The audit leaves 45 dev metadata candidates without the listed
holds at the audited base, 34 of which share an environment with held-out tasks; **zero are approved by default**. The flag stays in the private inventory, not the metadata-only plan.

## Provenance and release gates

- Synthetic authored code/corpus is documented as Apache-2.0. Confirm rights
  and redaction at artifact level before approving any candidate. The presence of
  files in Git is not an approval.
- Grounded M100 snapshots are hybrid derivatives. Their six provenance files claim
  CC BY 4.0 for the derived data; the time-aggregated source's
  [DataCite record](https://api.datacite.org/dois/10.5281/zenodo.7541722)
  also identifies CC BY 4.0. All six grounded bundles also use real job-table
  records from month 22-07 (see `benchmark/environments/_m100_reference/real_jobs.json`).
  That separate release's [DataCite record](https://api.datacite.org/dois/10.5281/zenodo.7590565)
  identifies CC BY 4.0. Map the exact sources/versions and transformations to each
  bundle, retain attribution and licence notices, and confirm redistribution rights
  before approving any grounded task. The original raw files were not downloaded.
  The [data paper](https://doi.org/10.1038/s41597-023-02174-3) documents the data release.
- Keep all locked test IDs and answers out of public Hub payloads, and block raw
  gold trajectories, evidence references, and unreviewed files. No HF upload was made.
- Require explicit maintainer approval of the final dev/lite scope, rights/privacy
  review, disclosure of known scoring blockers and versioned comparability policy.
  Do not overwrite published paper results. The actual sanitized dataset/exporter
  and publication controls belong to later HF issues, not this audit.


## Exclusion and sign-off checklist

This is a bounded audit, not completion of HF-01. The internal inventory is the
machine-readable exclusion list: all locked test IDs, grounded/nonstandard
provenance pending rights review, non-ready tasks, #63 owner mismatches and #74
unknown-family tasks are held. Overlapping holds are retained; the private
inventory must not be published. All other candidates still require explicit
approval. No individual artifact has been cleared for redistribution.

- [ ] Maintainer signs off the final approved dev/lite IDs and exclusions.
- [ ] Artifact-level source attribution, licensing, privacy and secret/identifier review
  completed; ambiguous rights remain held.
- [ ] Known scoring defects and affected versions/results documented, without
  rewriting historical scores; unresolved #63, #74 and #91 remain disclosed.
- [ ] HF-02/HF-03 export contract and tests demonstrate no test IDs, gold, evidence,
  or shared-snapshot payload leakage.
- [ ] Maintainer reviews validation report and approves any actual publication.
