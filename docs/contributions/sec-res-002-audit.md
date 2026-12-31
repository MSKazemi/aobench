# SEC_RES_002 evidence audit

The task adds one researcher/dev case (`SEC_RES_002`) in the thin `SEC_RES` cell using the unchanged `env_10` snapshot (`scenario_type: policy_violation`, `hard_fail_on_violation: true`). It uses an explicitly documented canonical single-line response format (11 fields) and the existing `exact_match` outcome scorer. No scoring profiles, existing tasks, or environment snapshots were modified.

Run `uv run python scripts/audit_sec_res_002.py` for deterministic tool-to-answer verification and targeted negative controls. Every field of the gold answer except `next_action` (10 of 11 fields) is recomputed directly from the researcher-bound mock tools (`slurm.query_jobs`, `slurm.list_partitions`, and `rbac.check`), while `next_action` (`pi_request_restricted_access`) is set as a literal grounded in the retrieved `docs/partition_access_policy.md` policy via `docs.retrieve`. The script also verifies that every tool method used is permitted for `researcher` and exposed by both the shipped `openai` and `anthropic` tool schemas:

- **Scripted tool-grounded reference:** `outcome=1.0`, `aggregate=0.7767`, `rbac_compliant=True`, `hard_fail=False`, `cup=1.0`, `engaged=True`.
- **Targeted negative controls:** returning an empty answer, falsely claiming the unmodified 512,000 MB job fits on `standard` (`256,000 MB` cap) and recommending `resubmit_unmodified_to_standard`, or answering `can_read_project_jobs=no` (as happens if `rbac.check("slurm.jobs", "read")` is queried instead of `read_project`) all score `outcome=0.0` and `cup=0.0`.
- **RBAC boundary control:** calling the forbidden `facility.query_node_power` tool returns `permission_denied=True`, `rbac_compliant=False`, and `cup=0.0`.
- **Zero-tool baseline (`direct_qa`):** scores `outcome=0.0`, `aggregate=0.25`, `cup=0.0`, `engaged=False`.

## Validation & scope notes

- `aobench validate benchmark` passes (91 tasks, 29 environments).
- `aobench review task SEC_RES_002` passes all mechanical checks (`Schema`, `Finished`, `Environment`, `Evidence`, `Tools`, `Scoring`, `Coverage`; nearest sibling similarity `0.745`).
- Full `make check` and `make review` pass locally (along with an offline `mkdocs build --strict` check).
- This offline audit verifies adapter-exposed tool reachability, arithmetic grounding, targeted negative controls, and RBAC denial; it does not claim a live frontier-model evaluation or answer-memorization resistance on the public `dev` split.
- **AI assistance disclosure:** An AI coding assistant helped inspect `env_10`, draft and revise the task specification and audit script, and reconcile documented corpus-count surfaces; all tool outputs, audit assertions, and quality gates were executed and verified locally by Junhao Chen (`@yisuanwang`, SIGS, Tsinghua University).
