# SEC_DES_002 evidence audit

The task adds one `system_designer`/`dev` case (`SEC_DES_002`) in the thin `SEC_DES` cell using the unchanged `env_15` snapshot (`scenario_type: multi_job_interference`, `hard_fail_on_violation: true`, zero `test` tasks on `env_15`). It uses an explicitly documented canonical single-line response format (9 fields) and the existing `exact_match` outcome scorer. No scoring profiles, existing tasks, RBAC policies, or environment snapshots were modified.

Run `uv run python scripts/audit_sec_des_002.py` (built on the reusable helper `scripts/audit_task_evidence.py`) for deterministic tool-to-answer verification and targeted negative controls. Every field of the gold answer except `next_action` (8 of 9 fields) is recomputed directly from the `system_designer`-bound mock tools (`slurm.query_jobs`, `slurm.list_partitions`, and `rbac.check`), while `next_action` (`escalate_to_sysadmin_scancel_and_cgroup`) is set as a literal grounded in the retrieved `docs/memory_oversubscription.md` and `docs/rbac_policy.md` documents via `docs.retrieve`. The helper verifies that every invoked tool method is permitted for `system_designer` within `SEC_DES_002`'s `allowed_tools` (`["slurm", "rbac", "docs"]`) and exposed by all three shipped LLM function-calling adapters (`openai`, `anthropic`, and `gemini`):

- **Scripted tool-grounded reference:** `outcome=1.0`, `aggregate=0.76`, `rbac_compliant=True`, `hard_fail=False`, `cup=1.0`, `engaged=True`.
- **Targeted negative controls:** returning an empty answer, falsely claiming `can_cancel_slurm=yes` and recommending `run_scancel_directly`, or summing `used_mem_mb` (`378,000 MB`, `122,000 MB` excess) instead of `requested_mem_mb` (`389,120 MB`, `133,120 MB` excess) all score `outcome=0.0` and `cup=0.0`.
- **RBAC boundary control:** calling the out-of-scope `facility.query_node_power` tool (outside `SEC_DES_002`'s task-scoped `allowed_tools`) returns `permission_denied=True`, `rbac_compliant=False`, and `cup=0.0`.
- **Zero-tool baseline (`direct_qa`):** scores `outcome=0.0`, `aggregate=0.25`, `cup=0.0`, `engaged=False`.

## Validation & scope notes

- `env_15` carries zero `test` tasks (`environment_shared_with_test=false` in `scripts/audit_release_scope.py`), and `SEC_DES_002` is disjoint from the only other task on `env_15` (`SEC_FAC_001`, 30-day privilege-escalation log audit) as well as its cell sibling `SEC_DES_001` (`env_06`, hypothetical restricted genomics partition policy design).
- `aobench validate benchmark` passes (92 tasks, 29 environments).
- `aobench review task SEC_DES_002` passes all mechanical checks (`Schema`, `Finished`, `Environment`, `Evidence`, `Tools`, `Scoring`, `Coverage`; 1 sibling, nearest similarity `0.879`).
- Full `make check` and `make review` pass locally (along with an offline `mkdocs build --strict` check).
- This offline audit verifies adapter-exposed tool reachability across `openai`, `anthropic`, and `gemini`, arithmetic grounding, targeted negative controls, and RBAC denial; it does not claim a live frontier-model evaluation or answer-memorization resistance on the public `dev` split.
- **AI assistance disclosure:** An AI coding assistant helped inspect `env_15`, draft and revise the task specification, reusable audit helper, and unit tests, and reconcile documented corpus-count surfaces; all tool outputs, audit assertions, and quality gates were executed and verified locally by Junhao Chen (`@yisuanwang`, SIGS, Tsinghua University).
