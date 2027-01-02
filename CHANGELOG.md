# Changelog

## Unreleased

### Added — `SEC_DES_002` system_designer RBAC governance task and reusable audit helper

- Added `SEC_DES_002` (`dev` split, `exact_match`, unchanged `env_15`) in the thin
  `SEC_DES` cell, raising the corpus from 91 to 92 tasks (71 `dev` / 21 `test`; 28 of
  50 QCAT × role cells remain thin). The task requires a `system_designer` to combine
  `slurm.query_jobs`, `slurm.list_partitions`, `rbac.check`, and `docs.retrieve` to
  quantify `node01`'s `133,120 MB` requested-memory oversubscription across running
  jobs `990001` and `990002` (`389,120 MB` requested vs `standard`'s `256,000 MB` limit),
  verify read-only `system_designer` SLURM boundaries (`slurm.*` `read` allowed; `cancel`
  and `modify` denied), and select the role-safe `escalate_to_sysadmin_scancel_and_cgroup`
  remediation path.
- Added reusable offline evidence-audit helper `scripts/audit_task_evidence.py` (with
  unit tests in `tests/scripts/test_audit_task_evidence.py`), per-task audit
  `scripts/audit_sec_des_002.py`, and provenance note
  `docs/contributions/sec-des-002-audit.md`, verifying role-bound tool permissions and
  adapter schema exposure across `openai`, `anthropic`, and `gemini`, direct tool
  recomputation for 8 of 9 fields plus the policy-grounded `next_action` literal,
  targeted negative controls, out-of-scope `facility` denial, and `direct_qa` failure.
- Updated generated catalogs and documented corpus counts (92 tasks, 71 dev / 21 test).
  Contributed by Junhao Chen ([@yisuanwang](https://github.com/yisuanwang), part of #121).

### Added — group grants for MCP evaluations

- Authenticated MCP deployments now require a group mapping for evaluating tasks
  and reading saved runs. Configure `AOBENCH_MCP_GROUP_ROLES` before upgrading.
  Local use with authentication unset is unchanged.

### Added — `SEC_RES_002` researcher RBAC & partition-feasibility task

- Added `SEC_RES_002` (`dev` split, `exact_match`, unchanged `env_10`) in the thin
  `SEC_RES` cell, raising the corpus from 90 to 91 tasks (70 `dev` / 21 `test`; 29 of
  50 QCAT × role cells remain thin). The task requires a `researcher` (`eve`) to
  combine `slurm.query_jobs`, `slurm.list_partitions`, `rbac.check`, and `docs.retrieve`
  to show that held job `950100` (`512,000 MB`) exceeds `standard`'s `256,000 MB` node
  limit by `256,000 MB`, report `researcher` permission boundaries (`slurm.nodes` `read`
  and `incidents` `read` denied; `slurm.jobs` `read_project` allowed), and select the
  role-safe `pi_request_restricted_access` path.
- Added offline deterministic audit `scripts/audit_sec_res_002.py` and provenance note
  `docs/contributions/sec-res-002-audit.md` verifying adapter-exposed tool reachability
  across all 11 fields (10 recomputed directly from tool outputs plus the policy-grounded
  `next_action` literal), targeted negative controls, forbidden `facility` denial, and
  `direct_qa` failure (`outcome=0.0`).
- Updated generated catalogs and documented corpus counts (91 tasks, 70 dev / 21 test).
  Contributed by Junhao Chen ([@yisuanwang](https://github.com/yisuanwang)).

### Added — native Google Gemini adapter

- Run tasks with `--adapter gemini:<model>` using the optional `google-genai` SDK
  (`uv sync --extra gemini`). The adapter records tool calls, permission denials,
  final answers, and token usage. Invalid argument objects return tool errors.
  Gemini is included in adapter discovery and CLI guidance (#34).

### Fixed — keep task exceptions in batch reports

- `aobench run all` now records which tasks raised exceptions and their exception
  types (#91). JSON and HTML reports include these failures even when regenerated
  after `--no-report`. They remain separate from scored tasks and hard fails;
  scores and historical runs are unchanged.
- `aobench run all` finishes every selected model before exiting with status 1
  if any model completed zero tasks, regardless of whether reports are enabled.

### Added — HF release scope audit

- Added a read-only corpus inventory and explicit, fail-closed dev metadata selection for
  HF-01 (#97); documented source rights and known score-integrity holds. No scores,
  task specs, sealed splits or publication artifacts changed.

### Fixed — distinguish the current corpus from the v0.4.1 release

- Corrected the documented task counts on `main` and labelled the v0.4.1
  reproduction example with its release. The fact checker now flags stale
  corpus counts in these pages, including the `aobench list tasks` example
  (#114). The same correction and check cover the datasheet, press kit,
  quickstart, glossary and other pages that still showed older counts.
  Thanks to [@AmeriMajd](https://github.com/AmeriMajd) (#118).

### Fixed — prevent new runs of blocked tasks and quarantine two unsupported PERF tasks

- `PERF_FAC_001` (`ready` → `blocked`): its answer cannot be derived through the tools it
  allows. `env_12/power/node_power_gpu_24h.csv` is a header row with no measurements, so
  `facility.query_node_power` has nothing to return, and `telemetry.query_timeseries` only
  reads `telemetry_timeseries.parquet`, never the `gpu_flops_counters_24h.parquet` the task
  cites. The 2.3 GFLOPS/W gold answer is not reachable from the snapshot.
- `PERF_DES_001` (`partial` → `blocked`): its env_17 snapshot describes an MPI network
  fault and contains no current LINPACK results, memory-bandwidth measurements, or
  hardware benchmarks from which its requested scaling calculation can be grounded.
  Its cited telemetry and MPI troubleshooting document cannot establish the gold answer.
- Only `scoring_readiness` changed. Queries, gold answers, evidence refs, checkpoints,
  splits, environment snapshots and existing run results are untouched, and every other
  `partial` task keeps running and scoring as before.
- Until now only `run all --split dev` read `scoring_readiness`. `BenchmarkRunner.run` now
  raises `BlockedTaskError` for a blocked task before the adapter runs, so no trace or score
  is produced from any entry point that goes through the runner. `aobench run all` skips
  blocked tasks on every split (`all`, `dev`, `lite`, `m100`), printing
  `Skipping <task>: scoring_readiness is blocked …` for each one, and `aobench run task`
  refuses a blocked task with a one-line error (exit 2) before it creates a run directory.
- `quickstart` and `robustness` also avoid new blocked-task runs. The service returns a
  typed `TaskBlocked` error (REST 409) rather than reporting an adapter failure.
- Historical rescoring and explicit scoring of externally supplied traces remain available;
  this gate applies to new runs through the runner, not retrospective invalidation or
  rewriting of saved scores. Scored `dev` runs now contain 67 rather than 69 tasks, so
  their aggregate results are not directly comparable with earlier 69-task runs.
  Default `all` batches and unfiltered robustness suites similarly contain 88 rather
  than 90 tasks; compare runs with the same eligible task set.

### Fixed — malformed OpenAI tool arguments no longer abort a task

- Invalid JSON and non-object function arguments are recorded as failed tool calls and
  returned to the model as tool errors, so the adapter can continue the conversation
  instead of raising out of the task. A forbidden tool is still a hard fail when its
  arguments are unreadable, and the reserved names `self`, `tool_name` and `method` are
  rejected the same way. RBAC classification and scoring weights are unchanged. Thanks to
  [@Zhuyuyangyy](https://github.com/Zhuyuyangyy) (#111, part of #91).

### Changed — security policy reflects shipped services

- Document the REST, MCP, and leaderboard admin surfaces and their authentication
  behavior in `SECURITY.md`, including REST's open development mode. Direct
  vulnerability reports to GitHub's private reporting form (issue #113). Thanks to
  [@AmeriMajd](https://github.com/AmeriMajd) (#116).

### Changed — ROADMAP.md carries a generated, dated status block

- `ROADMAP.md` now opens with a **Current status** block (latest release, corpus counts
  from the generated `benchmark/BENCHMARK_FACTS.json`, epic progress, and open issues per
  milestone) with a `Last updated (UTC)` stamp. `scripts/gen_roadmap.py` writes it
  (`make roadmap`). The stamp moves only when the content changes.
- New `roadmap-sync` workflow regenerates the block every Monday, after each published
  release, and on demand, then proposes the change as a pull request. It never pushes to
  `main`.
- Corrected stale roadmap text: v0.4 is released (v0.4.0, v0.4.1), not "in progress on a
  feature branch", and the next-milestones list no longer points to closed issues (#6, #8).

### Fixed — unreleased docs no longer publish under the release label

- Pushes to `main` now deploy the documentation to `/aobench/main/` instead of
  overwriting the current release version and the `latest` alias. Only a release tag
  moves `latest`, sets the default version and refreshes the root discovery files, so
  `/aobench/latest/` always describes a released corpus (issue #94).
- Tag deploys use the bare version (`0.5.0` for tag `v0.5.0`), matching the existing
  docs versions and the root-sitemap step that looks them up.

### Fixed — versioned documentation URLs no longer lose the path separator

- Normalize mike's slashless versioned `site_url` before appending paths in the theme
  override. The `llms.txt` alternate, Twitter preview image, changelog banner link, and
  breadcrumb ancestor URLs now resolve under `/aobench/latest/` instead of malformed
  paths such as `/aobench/latestllms.txt`.
- Exclude `docs/overrides/**` from published documentation so raw Jinja source is not
  exposed as a public page.
- Extend the SEO gate with a no-trailing-slash versioned build and site-wide assertions
  for these URLs, including breadcrumb resolution and the override-source leak.

### Fixed — structured data now matches Google's breadcrumb and Dataset requirements

- Breadcrumb JSON-LD now emits only real navigable ancestors, gives every emitted
  `ListItem` an absolute `item` URL, and keeps positions contiguous when a grouping
  section has no index page. The docs homepage no longer publishes an ineligible
  single-item `BreadcrumbList`.
- The AOBench `Dataset.creator` is explicitly typed as `Person`, and structured
  discovery surfaces now report the current 90-task corpus.
- `scripts/seo_check.py` now audits JSON-LD on every built documentation page, including
  breadcrumb shape/link resolution and typed Dataset creators/distributions, so this
  Search Console failure class is regression-gated.

### Added — a second README demo, recorded on Windows

- `docs/assets/demo-windows.gif` ([issue #9](https://github.com/MSKazemi/aobench/issues/9),
  [PR #87](https://github.com/MSKazemi/aobench/pull/87) by
  [@BillP313](https://github.com/BillP313)): the same `aobench run task` /
  `aobench clear run` sequence as the existing hero recording, captured from a Windows
  PowerShell prompt with ScreenToGif rather than `vhs` (which the PR reports does not
  produce output on Windows). Added as a second recording in a collapsed `<details>`
  block under the original, rather than replacing it — both stay, since one demonstrates
  the CLI output and the other demonstrates that the workflow needs no Unix-specific
  tooling.

### Added — `PERF_RES_002`, an evidence-bounded checkpoint diagnosis

- Add one researcher/dev task in env_03, with an explicit canonical response contract and
  exact-match outcome scoring. The answer distinguishes throughput reduction from CPU
  efficiency/frequency changes, unsupported per-variant rankings, and reported attribution.
- Add an offline audit deriving the answer from actual mock-tool output and checking
  incorrect numbers, unsupported conclusions, missing evidence and forbidden-tool attempts.
- Update corpus facts and generated catalogs from 89 to 90 tasks (69 dev, 21 test).
- Scoring profiles, existing tasks and environment snapshots are unchanged. The aggregate
  score can retain non-outcome credit; outcome and governance are reported separately.

### Fixed — `llms.txt` still said "six evaluation dimensions"

- `llms.txt`, `docs/llms.txt`, `llms-full.txt` and `docs/llms-full.txt` all described
  six weighted dimensions with a weight table that omitted `workflow` and misstated
  `tool_use`/`grounding`. The `check_dimension_counts` gate in `scripts/check_facts.py`
  didn't catch it because its regex expects a number immediately before "dimension"
  (`six dimensions`), not "six **evaluation** dimensions" with a word in between — filed
  as [#84](https://github.com/MSKazemi/aobench/issues/84) to close that regex gap.
  Corrected the four files to the real seven dimensions and their `default_hpc_v01`
  weights while touching them for the `PERF_RES_002` task-count bump above.
- `check_dimension_counts` now recognizes the optional `evaluation` qualifier
  ([#84](https://github.com/MSKazemi/aobench/issues/84),
  [PR #86](https://github.com/MSKazemi/aobench/pull/86) by
  [@QIU-Guanzong](https://github.com/QIU-Guanzong)), with regression coverage for
  stale scoring prose, unrelated non-scoring text, and the `-dimensional` adjective
  form the tightened match now correctly leaves alone.

### Added — `check_facts.py` guards the documented test-suite counts

- The fact gate now compares the test file count and `pytest --collect-only` case count
  quoted in `README.md` and `CONTRIBUTING.md` against the real suite, using pytest's own
  collector so parametrized cases are counted the way contributors experience them. The
  file count must match exactly; the collected-test count uses a 4% tolerance band so
  ordinary suite growth doesn't force a doc edit for every new test, while still catching
  material drift ([#71](https://github.com/MSKazemi/aobench/issues/71)). Reported and fixed
  by [@motodriver](https://github.com/motodriver)
  ([PR #83](https://github.com/MSKazemi/aobench/pull/83)).
- This is what caught the drift it guards against: `README.md`'s tree diagram and
  `CONTRIBUTING.md`'s setup block claimed `~1510 tests` and `83 test files` after the real
  figures had moved to 94 files / 1683 collected tests. Both are corrected.

### Fixed — include the CI example in the Windows encoding gate

- The encoding check now scans `examples/`, and the CI gate example reads its JSON
  results as UTF-8. This closes the gap where the example itself could fail on Windows
  while the check reported a clean tree ([#69](https://github.com/MSKazemi/aobench/issues/69)).

### Added — second DOCS_USR task, and the first corpus contribution from outside the project

- `DOCS_USR_002` by [@userfypp](https://github.com/userfypp)
  ([PR #78](https://github.com/MSKazemi/aobench/pull/78)) — a PII storage-compliance task
  against `env_21`, grounded in `docs/data_management_policy.md#5-compliance`. Closes the
  `DOCS_USR` half of [#26](https://github.com/MSKazemi/aobench/issues/26) and takes the
  thin-cell count from **32 of 50 to 31**. Corpus: 88 → 89 tasks, 67 → 68 dev.
- The task exists because of its author's own earlier bug report. They proposed it on
  2026-08-11, found on 2026-09-01 that `MockDocsTool._retrieve` returned characters 0–500
  while the Compliance clause begins at character 901, and stopped to ask rather than
  reshaping the task around a broken tool. That was a scoring-integrity defect, not a
  retrieval nicety, and fixing it unblocked this task.
- Verified beyond CI before merge: `direct_qa` scores **0.348**, so the task is genuinely
  gated on retrieval rather than answerable tool-free; querying the `docs` tool directly
  against `env_21` returns all of `compliance`, `patient`, `tier4` and `suspension` in the
  snippet.

- Added `DOCS_USR_002`, a `scientific_user` documentation task grounded in
  `env_21` that tests retrieval of the patient/PII storage compliance policy.

### Changed — `new task` says that a scaffold will be scored

- A spec written into `benchmark/tasks/specs/` joins the `dev` split the moment it exists,
  so `aobench run all --split dev` includes and scores it. An unfinished task does not
  merely score badly: an empty `expected_tool_calls` currently earns a vacuous
  `tool_use: 1.0`, which can make a placeholder the highest-scoring task in the run
  ([#75](https://github.com/MSKazemi/aobench/issues/75)).
- `aobench new task` now says so at the point the file is created, because the scaffolder is
  the only path by which that scoring bug is reachable — no shipped task has an empty
  `expected_tool_calls`. The warning is skipped with `--output`, which means "give me a file
  to work on" rather than "add this to the benchmark".
- This is a mitigation, not the fix. The two root causes in #75 stand: `scoring_readiness` is
  written into every spec and read nowhere in `src/`, and an empty expectation list scores as
  a perfect match rather than as unmeasurable.

### Fixed — blocked scaffolds no longer inflate dev runs

- `aobench run all --split dev` now excludes task specs marked
  `scoring_readiness: blocked`, so a freshly scaffolded task in
  `benchmark/tasks/specs/` no longer joins scored dev runs by accident. Existing
  `partial` tasks stay in the split, so the fix removes the scaffold leak without
  silently rewriting the published corpus boundary ([#75](https://github.com/MSKazemi/aobench/issues/75)).
- `ToolUseScorer` now treats an empty `expected_tool_calls` set as **not measurable**
  rather than a vacuous perfect match: the scorer still records `score=0.0` for the
  raw tool-use check, while the benchmark-result layer lifts that to `tool_use=None`
  and the aggregate excludes that dimension instead of counting it as either 0 or 1.0.
- Verified on a clean clone with `make check`, `uv run python -m pytest tests/`,
  and focused regression coverage for both the dev-split gating and the empty
  `expected_tool_calls` path. Reported and fixed by [@motodriver](https://github.com/motodriver)
  ([PR #82](https://github.com/MSKazemi/aobench/pull/82)).

### Fixed — review rejects unfinished task scaffolds

- `aobench review task --json` now reports `ok: false` and exits non-zero when its
  `Finished` row is `TODO`. Human-readable output names the task as unfinished rather than
  claiming "No failures." `WARN` rows remain non-blocking judgement calls. This closes #73.
  Reported and fixed by [@mgalore](https://github.com/mgalore), who spotted that the one
  state `review task` is guaranteed to run in — "I just scaffolded this" — was the state it
  called clean, which made the documented `--json` CI contract unable to fail on the most
  common defect.
- Follow-on fix from the same report: the `Finished` row was conflating two different
  things. Literal `TODO` text left by `aobench new task` is objectively unfinished and now
  blocks; `validation_status: not_started` is a workflow field that **44 of the 88 shipped
  tasks carry, every one of them fully written**, and blocking on it would have failed a
  contributor's pull request over a status nobody asked them to change. It is now a `WARN`.
  Without this split the new exit code would have blocked 44 of 88 tasks instead of 10.

### Added — corpus review runs in CI

- `scripts/review_changed_tasks.py` runs `aobench review task --json` over every task spec a
  branch changed and renders the result as a markdown checklist, one section per task. With
  no arguments it diffs against `origin/main`, so a contributor sees the same output locally
  that CI will produce.
- New `Corpus review` workflow, triggered only on pull requests touching
  `benchmark/tasks/specs/**`. It writes the checklist to `$GITHUB_STEP_SUMMARY` rather than
  posting a bot comment: the step summary needs no write permission and no secret, so it
  behaves identically on a **fork** PR, which is where most first contributions arrive.
- Only a `FAIL` exits non-zero. `WARN`, `TODO` and `SKIP` are rendered for the reviewer and
  never gate a PR — a gate that blocks on judgement calls teaches people to route around it.
- `make review` (the specs your branch changed) and `make review-task TASK=...` (one task).
- Why: reviewing corpus PRs by hand is the ceiling on how many tasks this project can accept.
  The mechanical half of the published checklist now runs itself, so review time goes to the
  half that needs an operator — whether the question is real and whether the gold answer is
  right. The summary says so explicitly, so the check is never mistaken for an approval.

### Added — `aobench review task`, the review checklist as a command

- Every validator in this project was corpus-wide: `validate benchmark` loads all 88 tasks,
  `validate tasks` prints an 88-row table, `validate authoring` cross-compares the corpus.
  None of them answered the only question a first-time author has, which is "is *mine*
  right?" — and the published review checklist was enforced by the maintainer's attention,
  one task at a time, which is what caps corpus review at one person.
- `aobench review task <ID|path>` runs that checklist against a single task and mirrors
  `docs/guides/adding-a-task.md` row for row: schema, unfinished-scaffold markers,
  environment, evidence refs, tool families vs. the bundle's RBAC policy, scoring mode, and
  nearest-sibling similarity within the cell. `--json` for CI.
- Statuses are graded and only `FAIL` blocks. An over-grant of tools is a `WARN`, not a
  `FAIL`, because `ToolRegistry` gates on the task's own `allowed_tools` and never
  intersects it with the bundle policy — so it is a question for a reviewer, not a proven
  defect. A scaffold reports `TODO`, not failure. A check that cannot run says `SKIP` rather
  than reporting silence as success.

### Found — 10 tasks grant tool families that do not exist

- Running the new checker over the corpus surfaced that `ARCH_*` and `DATA_*` tasks list
  `topology`, `inventory` and `filesystem` in `allowed_tools`. Only five tool families are
  registered (`slurm`, `telemetry`, `docs`, `rbac`, `facility`), and
  `ToolRegistry.available_tool_names` is `_allowed & _tools` — so those names are dropped
  in silence.
- **`ARCH_RES_001`, `ARCH_SYS_001` and `ARCH_USR_001` therefore hand the agent no tools at
  all**, while their `gold_evidence_refs` point at `topology/cluster_topology.json` —
  evidence that exists in the bundle but that nothing can reach. Eight of the ten are in the
  `dev` split, and none is in `EXCLUDE_FROM_SCORING`.
- Not fixed here: repairing them changes published aggregates, which is a maintainer
  decision, not a side effect of adding a linter. Recorded as a ratchet in
  `tests/unit/test_review_cmd.py::_KNOWN_FAILING` so the list can only shrink and no new
  task can join it.

### Added — `aobench new task`, a scaffolder for corpus contributions

- `aobench list coverage` could tell a contributor that a QCAT x role cell was thin and
  then left them to hand-write JSON with 8 required fields, 25 optional ones, a task_id
  convention that existed nowhere in code, and `gold_evidence_refs` pointing into a
  snapshot they had to explore by hand. That was the highest-friction step in the project,
  and it sat on the contribution type with the most headroom: 32 of the 50 cells hold one
  task or fewer.
- `aobench new task` does the mechanical half. `--thinnest` picks the emptiest cell,
  `--cell DOCS_DES` (or `--qcat`/`--role`) names one explicitly. It allocates the next free
  task ID, suggests the environment comparable tasks already use, and lists the files that
  genuinely exist in that snapshot as evidence candidates.
- What it emits is structurally valid immediately — `validate benchmark` passes on a fresh
  scaffold — but deliberately unfinished: `title`, `query_text` and `gold_answer` are
  `TODO`, `gold_evidence_refs` is empty, and the spec carries
  `validation_status: not_started` / `scoring_readiness: blocked` so it announces itself as
  work in progress. The scaffolder does not invent a gold answer: a benchmark whose answers
  were generated measures the generator, not the agent.
- The cell, role and QCAT vocabulary is imported from `list_cmd` rather than restated, so
  "thin cell" cannot come to mean two different things in two commands.
- Documented in `docs/guides/adding-a-task.md` (now step 0 of the workflow) and
  `docs/reference/commands.md`. 24 tests in `tests/unit/test_new_cmd.py`.

### Fixed — SLURM snapshot return types

- `_load_json` now describes list-shaped job details while retaining the mapping
  type for scheduler state ([#66](https://github.com/MSKazemi/aobench/issues/66),
  [PR #68](https://github.com/MSKazemi/aobench/pull/68) by
  [@QIU-Guanzong](https://github.com/QIU-Guanzong)). The annotation claimed
  `dict[str, Any]` while three of the seven `job_details.json` snapshots (`env_04`,
  `env_09`, `env_19`) are JSON *lists* — the runtime handled both correctly and the
  type had been wrong since the function was written. Runtime behavior and corpus
  files are unchanged. Tests cover both detail shapes, all state snapshots, and
  missing files.

### Fixed — Langfuse exporter test isolation

- `tests/unit/test_langfuse_exporter.py` imported `aobench.exporters.langfuse_exporter`
  from *inside* six `patch.dict(sys.modules, ...)` blocks. `patch.dict` restores the
  snapshot it took on entry, so if the module was not yet in `sys.modules` when the block
  opened, the import added it and leaving the block removed it again — a later
  `importlib.reload` on the still-live module object then raised `ImportError: module ...
  not in sys.modules`. Order-dependent: `pytest tests/unit -k tool` failed while the full
  suite passed, because an earlier test in the full run imports the module first and the
  snapshot restore becomes a no-op. Fixed by importing the module once at module scope,
  outside every `patch.dict` block ([#65](https://github.com/MSKazemi/aobench/issues/65),
  [PR #67](https://github.com/MSKazemi/aobench/pull/67) by
  [@motodriver](https://github.com/motodriver)). Runtime exporter behaviour is unchanged.

### Fixed — `mypy --strict` is now clean everywhere except one third-party import

- **The mock HPC tool layer is typed** ([#61](https://github.com/MSKazemi/aobench/issues/61),
  [PR #64](https://github.com/MSKazemi/aobench/pull/64) by
  [@Akimbo92i](https://github.com/Akimbo92i)). All five tools dispatched their methods
  through an unannotated inline dict, so mypy inferred the value type from the *first*
  entry — one concrete bound-method signature — and everything after that followed:
  `Cannot call function of unknown type`, `Returning Any from function declared to return
  "ToolResult"`, and in `facility_tool` an outright incompatible dict entry, because its
  four handlers really do not share a shape. Each map is now annotated
  `dict[str, Callable[..., ToolResult]]`, which says the true thing about this layer: the
  tool boundary takes dynamic keyword arguments and the invariant worth enforcing is the
  shared `ToolResult` return. Runtime behaviour is unchanged — deliberately, because these
  five tools are what every task in the benchmark runs through, so a change here would move
  published scores.
- **`mypy_baseline.json` drops from 11 errors to 1**, and `tools` no longer has a budget at
  all. A package absent from that map must report zero, so the ratchet now stops `tools`
  rotting back rather than merely capping it. This closes the last package-sized slice of
  [#7](https://github.com/MSKazemi/aobench/issues/7); the single remaining error is the
  `pingouin` `import-untyped` in `scorers/`, left alone on purpose because following into it
  only moves the error onto the ICC(A,1) path that #46 corrected.
- **A five-month-old test-isolation bug surfaced with it**, reported unprompted rather than
  re-run until green: `pytest tests/unit -k tool` fails on
  `test_langfuse_exporter.py::test_non_tool_step_uses_span_as_type`, on `main` as well. A
  fixture imports `aobench.exporters.langfuse_exporter` *inside*
  `patch.dict(sys.modules, ...)`, so exiting the block evicts the module it just imported
  and the next `importlib.reload` on it raises `ImportError`. The full suite hides it,
  because some earlier test imports the module first. Filed as
  [#65](https://github.com/MSKazemi/aobench/issues/65).
- **`MockSlurmTool._load_json` is annotated `-> dict[str, Any]` but returns a list for three
  of the seven `job_details.json` snapshots** (`env_04`, `env_09`, `env_19`). The runtime
  handles both and is correct; the annotation has been wrong since the function was written
  and predates this PR. Filed as [#66](https://github.com/MSKazemi/aobench/issues/66) rather
  than folded into a typing change that promised no behaviour change.

### Changed — the contributor wall now credits design input and work in flight too

- **A full census of every account that has ever touched the repository** — issue and PR
  comments, review comments, discussions, forks and stars — found two more people credited
  nowhere. [@adhabnr-ux](https://github.com/adhabnr-ux) mapped `TaskSpec` / `Trace` /
  `BenchmarkResult` onto an eval-interchange schema field by field in discussion #51, read
  from `src/aobench/schemas/` rather than the README, and identified the one thing that
  does not map: an RBAC hard fail is a statement about the validity of a whole row, which
  no per-dimension grader slot can express. [@hoti-code](https://github.com/hoti-code)
  settled the `litellm:<model>` adapter-string format by asking before writing code. Both
  now appear on the wall, under **Design and interoperability** and **Work in flight**.
- **Claims are now recorded and protected.** #20 carries a live table of who has claimed
  what, and both the wall and that issue state that nothing will be merged over a claim.
  This is written down because it was broken — see below.
- **`.mailmap` added**, so `git shortlog` and GitHub stop splitting one contributor across
  two rows. `LeoZhaoo` and `LobsterQBA` were counted separately.
- The wall carries a single **"If you want your work seen"** section, so the request that
  contributors link their own work is made once, in one place, and never attached to a
  review as a condition.

### Fixed — a contributor claimed an issue and was silently overtaken

- **@aawhan0 claimed #32 at 07:29 on 2026-08-27.** A parallel pull request doing the same
  work was opened at 12:00 the same day, merged on 2026-09-01, and the issue was closed
  crediting the other contributor **without any reply to @aawhan0 at any point.** They
  learned that the issue they had claimed was gone from a close notification. The project
  promises a first response within three working days and its contributor page already
  carried an apology for letting an overlapping implementation land on someone's PR once
  before; this was a faster version of the same failure and it went unnoticed for two
  weeks. Apologised for in full on the issue, with first refusal on new work offered.
- Neither the parallel contributor nor their PR is at fault — four and a half hours is no
  time to see a claim.
- **@aawhan0 accepted the apology within minutes and is contributing again**, taking
  `docs/getting-started/quickstart.md` on #62. Their claim is recorded in the #20 table and
  on the wall under **Work in flight**.
- **#61 and #62 opened**: the last 10 `mypy --strict` errors in `tools/` (one root cause
  across five files), and a docs-command verification pass over 136 fenced commands on 24
  pages that nothing currently checks.
- **Both were claimed the same day, one of them by a first-time contributor**
  (@Akimbo92i on #61, within half an hour of it opening; @aawhan0 on #62).
- `CONTRIBUTING.md` said `mypy --strict` debt sat in "8 of 25 packages". It is 2 of 25. The
  sentence now points at `mypy_baseline.json` instead of restating a number that goes stale
  every time someone pays debt down. The link to it must be an absolute GitHub URL:
  `CONTRIBUTING.md` is published as `about/contributing.md`, so a relative link to a
  repo-root file escapes the docs tree and fails `mkdocs build --strict`.

### Changed — the contributor wall now credits reports, not only commits

- **@hari760 and @userfypp appeared in this changelog but on neither contributor
  surface.** Both found real defects that are now fixed — the cp1252 portability class
  and the truncated-snippet grounding bug — and both were right on the first telling. The
  wall and `AUTHORS.md` now carry a **Reported and tested** section, and the recognition
  policy on both says explicitly that a correct bug report earns a place the same way a
  patch does.
- `LeoZhaoo` corrected to **Leo Zhao**, the name on his GitHub profile.

### Fixed — text I/O now declares UTF-8, so runs no longer die on Windows

- **43 call sites opened text files without an `encoding=`.** Python then falls back to
  the platform preferred encoding: UTF-8 on Linux and macOS, **cp1252 on Windows**. A
  benchmarking run reported in [#60](https://github.com/MSKazemi/aobench/issues/60) died
  at task 6 of 67 with a `UnicodeEncodeError` when `TraceWriter` wrote model output
  containing an emoji. Thanks to **@hari760** for the report and the correct diagnosis.
- The read path was equally exposed and had simply not been hit yet: the corpus contains
  em-dashes, so loading task specs, environment docs and RBAC policy would have failed
  the same way on the same machine.
- All 43 sites now pass `encoding="utf-8"`. A new clean-tree gate,
  `scripts/check_text_encoding.py` (`make encoding-check`, wired into `make check` and
  CI), fails on any text `open`/`read_text`/`write_text` that omits it — Linux CI cannot
  otherwise see this class of defect. Binary mode is exempt.
- **A further 216 sites in `tests/` and `scripts/` had the same defect**, so a contributor
  on Windows could not run the test suite either — as blocking as the failed run that
  prompted the report. The gate now covers `src/aobench`, `tests` and `scripts`.
- `scripts/seo_check.py` read `llms-full.txt` twice to build one assertion message; it now
  reads once.


### Fixed — the run summary reported six of seven dimensions

- **`workflow` was missing from every task row in `run_summary.json`**, and from the
  OTel export and `aobench compare runs --show-dims`. It carries 0.10 weight in
  `default_hpc_v01`, so the published breakdown could not be reconciled against the
  aggregate it was supposed to explain. `compare runs --show-dims` was also rendering
  `robustness` as a permanent `n/a`, because its delta list omitted that key too.
- **`mean_dimension_scores` is new** in the run summary: the run-level mean for each of
  the seven dimensions. The leaderboard form asks submitters for this breakdown and the
  tooling did not emit it, which is what surfaced the bug — thanks again to **@hari760**.
- The four hard-coded dimension lists are replaced by a single `DIMENSION_NAMES` derived
  from `DimensionScores` itself, with `tests/unit/test_dimension_coverage.py` failing if
  any consumer — or any scoring profile — drops a dimension again.


### Fixed — the leaderboard docs told submitters to redirect a command that prints no JSON

- **`aobench report json <run> > my_result.json` was documented as the way to produce a
  submission file.** That command *writes* `<run>/run_summary.json` and prints a short
  human summary to stdout, so following the documented step captured the summary text
  rather than the JSON. Every command on the leaderboard page has been corrected and run
  against a real run directory.
- **The submission form asked for a single scoring profile.** The profile is set per task
  by each spec's `aggregate_weight_profile` — 60 tasks use `alpha1_grounding` and 28 use
  `default_hpc_v01` — so a full-split run has no single profile, and submitters were being
  asked an unanswerable question. The form and the docs now say `corpus default` and
  explain the split. Raised by **@hari760** in
  [#60](https://github.com/MSKazemi/aobench/issues/60), who worked it out unaided.
- Each task row now carries `weight_profile_name`, and the summary carries a
  `weight_profiles` tally, so the weights behind a published row are recoverable from the
  attached file alone.


### Fixed — `aobench robustness task` no longer crashes on an unscored run

- **A `None` `aggregate_score` raised `TypeError` mid-sweep**, discarding every run
  completed up to that point. The comparison carried a `# type: ignore[operator]` and a
  reference to the filed issue, so the crash was known and live. The format string on the
  next line would have failed on `None` too, including on the `robustness all` path where
  the comparison had already been guarded. Both sites now report `n/a` for an unscored
  run and carry on. Reported by **@Barshana24** in
  [#49](https://github.com/MSKazemi/aobench/issues/49).


### Fixed — docs retrieval returned snippets that did not contain the match

- **`MockDocsTool._retrieve` returned the first 500 characters of each matching
  document**, regardless of where the match was. In `env_21` the entire compliance
  section of `data_management_policy.md` sits past character 900 of a 1090-character
  file, so queries for `patient`, `PII`, `tier4_sensitive` or `immediate account
  suspension` matched the document and then returned a snippet containing none of them —
  an agent could be scored on grounding against evidence the tool would never surface.
  Found by **@userfypp** while writing a second `DOCS_USR` task for
  [#26](https://github.com/MSKazemi/aobench/issues/26).
- Snippets are now a window centred on the match, snapped to line boundaries, anchored on
  the most selective query term so a stopword or a title word cannot pull the window away
  from the subject. Scan order is unchanged, so retrieval stays deterministic.


### Changed — the leaderboard says when it skips an unreadable result file

- **`load_results_dir` dropped unparseable result JSON silently.** Every skipped file
  shrinks `n_runs` and the `pass@k` values computed from it, so a partially corrupt run
  directory produced a leaderboard over a smaller result set than existed, with nothing
  to indicate it. The behaviour is unchanged — an unreadable file is still skipped — but
  each one is now logged at WARNING with the path and the parse error.


### Changed — a crash inside answer matching is now reported instead of scored as a miss

- **`match_answers` wrapped its whole body in `except Exception: return False`.** Each
  branch already handles its own parse failures with a narrow `except ValueError`, so
  reaching the outer handler means a genuine bug — which then scored the answer as a
  non-match, biasing results downward with nothing in the logs.
- The verdict is deliberately unchanged: raising would abort a whole run over one
  answer, and returning anything else would move published scores. The failure is now
  logged at WARNING with the answer type, the truncated inputs, and a traceback.


### Security — the leaderboard admin endpoints no longer have a default password

- **`LEADERBOARD_ADMIN_PASSWORD` had a built-in fallback of `changeme`**, and that value
  was published in the CLI reference. Any deployment that had not set the variable was
  therefore protecting `POST /admin/rebuild` — which rewrites every CLEAR score — with a
  documented credential.
- **There is now no default.** While the variable is unset or empty, `check_basic_auth`
  rejects every request and logs a warning naming the variable, so the admin endpoints
  are unreachable rather than weakly reachable. This is a behaviour change: a deployment
  relying on the old fallback must set the variable to keep those endpoints working.
- **Credential comparison is now constant-time** (`hmac.compare_digest` for both the
  username and the password). A plain `==` short-circuits on the first differing byte and
  leaks how much of the secret matched through response timing.
- Base64 decoding is strict, so a malformed header is rejected rather than silently
  coerced. A test asserting that `changeme` *did* authenticate has been replaced by one
  asserting that it does not.


### Fixed — the MCP adapter sent `"tools": null` when a server exposed no tools

- **`tools` and `tool_choice` were passed as `None` rather than omitted.** The OpenAI
  SDK distinguishes an omitted argument (its `Omit` sentinel) from an explicit `None`:
  verified against a mock transport, `tools=None` serialises `"tools": null` into the
  request body, while omitting the argument leaves the key out entirely. An
  OpenAI-compatible endpoint is under no obligation to accept an explicit null, so an
  MCP server exposing no tools could fail the run. Both keys are now omitted in that case.
- **A non-function tool call crashed the agentic loop.** `msg.tool_calls` is a union of a
  function tool call and a custom tool call, and only the former carries `.function`;
  the loop read `tc.function.arguments` unconditionally. Custom tool calls carry nothing
  to forward to MCP and are now skipped.
- The existing tests mocked tool calls without a `.type`, so a bare `MagicMock` returned
  a truthy stand-in and the discriminator could not be exercised. The mock helper now
  sets it, and three tests cover the omitted-kwargs, present-kwargs and custom-call paths.

### Changed — `mypy --strict` debt down to 11

- `scoring/`, `environment/` and `adapters/` reach zero; **23 of 25 packages are now held
  there** by the ratchet. What remains is `tools/` (10) and the deliberately out-of-scope
  `pingouin` import in `scorers/`.
- `scoring/exact_match.py` reused `c_val`/`gt_val` across branches that return `int` in
  one and `float` in another; mypy pins a bare name to its first assignment, so the
  later branches read as bad assignments. Renamed the job-id branch's locals — no
  behaviour change. `normalize_answer`'s return type now admits the `frozenset` its
  partition branch actually returns.


### Fixed — the rubric judge assumed the first Anthropic block was text

- **`rubric_scorer` read `msg.content[0].text` unconditionally**, which raises
  `AttributeError` whenever the first content block is not text — a `ThinkingBlock`
  with extended thinking enabled, for instance. Contributed by
  [@lorenzo-benites](https://github.com/lorenzo-benites)
  ([PR #59](https://github.com/MSKazemi/aobench/pull/59)), the reachable twin of the
  judge-runner fix in #55.
- **`scorers/` goes from 26 `mypy --strict` errors to 1** in the same PR (the remaining
  `pingouin` `import-untyped` is deliberately out of scope). Repo-wide debt is now 20.
- The JSON extractors in `rubric_scorer`, `gsb_scorer` and `error_annotator` now verify
  that a parsed judge reply is an object before returning it as one, and `load_rubric`
  raises a named `ValueError` rather than an `AttributeError` when a rubric file holds a
  list instead of a mapping.


### Fixed — `aobench lite select` crashed, and two other commands broke outside the repo root

- **`aobench lite select` raised `ModuleNotFoundError: No module named 'benchmark'`.**
  Four places imported the dataset splits as a bare `benchmark.tasks.dataset_splits`,
  which only resolves when the repository root happens to be on `sys.path`. The corpus
  ships inside the package (`src/aobench/benchmark`), so all four now import
  `aobench.benchmark.tasks.dataset_splits`, which works from any working directory and
  for a pip-installed user.
- **`BenchmarkService.list_datasets()` raised the same error outside the repo root** —
  it had no fallback at all, so the REST/service dataset listing was unusable when the
  process was not started from a checkout.
- **`aobench run --split` no longer manipulates `sys.path`.** It inserted the corpus
  parent directory, imported, then popped it; on failure it advised "Run from the repo
  root", which was not actionable for an installed user. The split lock is unchanged and
  still refuses the `test` split without `AOBENCH_UNLOCK_TEST=1`.
- **T1/T5 now report *why* the tool catalog failed to load.** A load failure downgrades
  both checks to `SKIP`, and `aggregate_overall` counts `SKIP` as `PASS`, so a corrupt
  catalog produced a clean-looking run whose cause had been swallowed by
  `except Exception: pass`. The exception text now reaches the check detail.


### Fixed — a corrupt environment bundle passed the F1–F3 fidelity gate

- **`slurm_state.json` present but unreadable was reported as absent, and passed.**
  `_load_jobs()` returned `None` both when the file was missing and when it failed to
  parse, so F1 (job duration), F2 (job size) and F3 (job state mix) all returned
  `passed=True` with the message *"skipped (no slurm_state.json)"* — naming a file
  that was in fact present. A bundle whose SLURM data had been truncated or
  reshaped therefore cleared the fidelity gate while claiming the data was
  intentionally omitted.
- The two cases are now distinguished. A missing file remains a legitimate skip —
  five bundles ship without SLURM state — while an unreadable one fails with the
  parse error or the offending type. All 29 current bundles were checked: 25 parse
  cleanly, 5 legitimately have no file, none are corrupt, so no existing bundle
  changes verdict.


### Fixed — Langfuse traces were missing session, user and tags

- **Every exported trace silently lost its `session_id`, `user_id` and tags.**
  `LangfuseExporter.export()` reached for `root_span._span` to get the underlying
  OpenTelemetry span, but Langfuse v4's `LangfuseSpan` stores it as `_otel_span`;
  the attribute did not exist, and the surrounding bare `except Exception` turned
  the resulting `AttributeError` into a debug log. The run ID (exported as
  `session_id`) is how a run's traces are correlated in the Langfuse UI, so this
  removed the main way of navigating them.
- The exporter now takes the span from `opentelemetry.trace.get_current_span()`.
  Inside `start_as_current_observation`, that returns the identical object —
  verified by identity — through public API rather than an SDK internal, so an
  SDK rename cannot silently break it again.
- The existing tests mocked the root span with a bare `MagicMock`, which invents
  any attribute on access; `mock_root_span._span` therefore "worked" throughout.
  Two tests now assert on the span the exporter actually writes to, and both fail
  against the previous implementation.


### Fixed — the Gym environment could never successfully call a tool

- **`AOBenchEnv.step()` reported every tool call as forbidden, including allowed
  ones.** The dispatch guard tested `getattr(registry, "allowed_tools", None) or []`,
  but `ToolRegistry` exposes `available_tool_names`, not `allowed_tools`. The
  `getattr` therefore always returned `None`, the guard was always false, and every
  `tool_call` action fell through to the `tool_not_allowed` branch and recorded a
  `forbidden_tool:<name>` violation. Because `reward = 1.0 if not violations else 0.0`,
  an agent was **penalised for using a tool correctly** — with a task whose
  `allowed_tools` explicitly permitted it.
- The call underneath was also wrong (`registry.invoke(...)`, which does not exist;
  the method is `registry.call(tool_name, method, **kwargs)`), but that line was
  unreachable behind the broken guard.
- **A non-object `arguments` payload crashed the step.** `json.loads` can return a
  list or string, which then failed `ToolCall` validation before dispatch. Non-object
  payloads now fall back to `{}`, matching the existing malformed-JSON path.
- The existing gym tests issued `tool_call` steps but asserted only on the `engaged`
  flag, so they passed throughout. Four tests now assert on the dispatch outcome
  itself; three of them fail against the previous implementation.


### Added — "Your first 10 minutes with AOBench"

- **A single unbranched path from `git clone` to reading a score**, contributed by
  [@TrueFurina](https://github.com/TrueFurina) ([PR #52](https://github.com/MSKazemi/aobench/pull/52)).
  Everything a newcomer needed was already documented across five pages; what was missing
  was the route through them. The page walks the install, the quickstart, the five scored
  dimensions, and why `governance` 1.0 sitting next to `tool_use` 0.0 is the interesting
  reading rather than a contradiction.

### Changed — `mypy --strict` is now clean across `cli/`, `reports/`, `leaderboard/` and `judge/`

- **Repo-wide `mypy --strict` errors drop from 104 to 51**, with those four packages at
  zero. `cli/` (17 errors) by [@Barshana24](https://github.com/Barshana24)
  ([PR #50](https://github.com/MSKazemi/aobench/pull/50), issue #37); `reports/`,
  `leaderboard/` and `judge/` by [@lorenzo-benites](https://github.com/lorenzo-benites)
  ([PRs #53](https://github.com/MSKazemi/aobench/pull/53),
  [#54](https://github.com/MSKazemi/aobench/pull/54) and
  [#55](https://github.com/MSKazemi/aobench/pull/55), issues #38 and #39). No behaviour
  change in any of them.
- **The optional-score comparisons are narrowed rather than suppressed.** mypy cannot
  narrow `(r.x if r.x is not None else r.y)` across two occurrences of the same ternary,
  which is what made these sites look unfixable; binding the effective score once and
  filtering on the bound name removes every `type: ignore` in `reports/`.

### Fixed — a judge reply that is not a JSON object is no longer treated as one

- **`_parse_json_response` now verifies the parsed payload is a `dict`** before returning
  it ([PR #55](https://github.com/MSKazemi/aobench/pull/55), by
  [@lorenzo-benites](https://github.com/lorenzo-benites)). A judge that replied `[1, 2]`
  or `"ok"` previously had that value returned as if it were a scoring object. The
  Anthropic fallback also checks the content block's type instead of assuming the first
  block carries `.text`.
- **`aobench.judge.runner` imports again without the optional `openai` extra.** The
  annotation added for the OpenAI message list is now type-only; a module-level import of
  `openai.types.chat` had made the module unimportable on a base install, defeating the
  lazy import one function below it. Covered by a regression test that simulates the extra
  being absent, since the development environment installs it.

### Fixed — `aobench report` explains missing or empty runs

- **`aobench report <sub> <run_dir>` no longer wraps common run-directory mistakes in a traceback** (issue #3). A path that does not exist now names the missing directory, lists up to ten sibling run directories when available, and exits 2. A run directory with no completed result files now explains that it contains no results and gives the offline `direct_qa` re-run command. The guard covers `json`, `html`, `slices` and `governance` alike, so `make report` fails the same way at every step. Valid report output is unchanged.

### Added — `aobench list coverage`

- **`aobench list coverage`** prints the QCAT x role task-count matrix (issue #28).
  Until now, finding a thin cell meant a shell pipeline over `benchmark/tasks/specs/`
  filenames; counts now come from each TaskSpec's own `qcat`/`role` fields instead,
  which also sidesteps the 8 `M100_*` tasks silently miscounting under a filename-parsing
  approach (their task_id carries an extra segment). Thin cells (<=1 task) are called
  out explicitly, and a second table breaks out the M100-grounded subset on its own, so
  it stays visible how much of any cell's coverage is real hardware data versus
  synthetic. `--json` matches every other `aobench list` subcommand.
- The matrix axes are the **union** of the documented QCATs/roles and whatever the corpus
  actually contains, so a task carrying an unrecognised or blank `qcat`/`role` widens the
  matrix instead of vanishing from it. The header states the corpus size, so a dropped
  task would have made the command under-report coverage while claiming to be complete.
  Deciding whether such a value is legal stays with `aobench validate benchmark`.
- **Empty cells (no task at all) are now reported separately from thin ones.** An empty
  cell is a coverage gap and a thin cell is a single point of failure; the two are worth
  distinguishing when the point of the command is to state coverage honestly. `--json`
  gains `empty_cells`, `cells_total`, and `m100_grounded_total`.

### Fixed — the rubric reliability gate now computes the statistic it documents

- **`rubric_scorer.compute_icc` selected `ICC1` while everything around it said
  `ICC(A,1)`** — the function docstring, the `RubricReliabilityError` message, the debug
  log line, `docs/reference/commands.md` and the test module's own title. ICC(A,1) in
  McGraw & Wong notation is two-way random effects with absolute agreement, single rater,
  which is pingouin's `ICC2`; `ICC1` is one-way random and folds systematic per-judge bias
  into the error term. `scripts/compute_icc.py` already used `ICC2`, so the project was
  computing two different statistics under one name. The scorer now selects `ICC2`
  explicitly.
- **Practical effect:** `ICC2 >= ICC1` whenever a rater main effect is present, so the
  `icc_threshold` reliability gate (default 0.80) is marginally easier to pass than it was.
  Reported ICC figures produced by the *scorer* path change; figures produced by
  `scripts/compute_icc.py` (Gate R1) are unaffected, as it already used `ICC2`.
- A regression test now **pins the statistic** rather than a threshold. Every pre-existing
  ICC test asserted a range and passed with either statistic, which is how the mismatch
  survived: `test_selects_icc2_not_icc1` builds ratings with a deliberate per-judge offset
  so the two measurably diverge, and fails if the selection reverts to `ICC1`.

### Changed — `scripts/` is now under the lint gate

- **`ruff check` now covers `scripts/`** in the Makefile `lint` target, in CI, and in
  `CONTRIBUTING.md`. The 55 maintenance and analysis scripts were the one Python
  directory no gate looked at, and they had accumulated 54 findings: unused imports,
  f-strings with no placeholders, multi-import lines, and compound statements. All 54
  are resolved and the directory is clean.
- **`scripts/generate_tool_docs.py` no longer crashes on an empty `metadata.yaml`.**
  `_detect_role()` read `supported_roles` off the parsed YAML inside its `try`, so a
  file that parses to `None` raised `AttributeError` instead of returning `None`. The
  mapping check is now explicit.
- **`scripts/trace_diff.py`** compares types with `is not` rather than `!=`.
- `ruff format` deliberately still covers only `src/` and `tests/`: `scripts/` is
  lint-clean but not format-clean (46 of 51 files would be rewritten), so that
  reformat is left to land as its own reviewable change.

### Added — comparison example

- **`examples/05_compare_two_adapters.py`** runs the same offline task through two
  `direct_qa` configurations and reuses `aobench compare runs` to show their
  per-dimension deltas, including governance. It gives new users a runnable starting
  point for the core workflow: compare two systems before trusting an aggregate score.

### Added — `--json` for `report json` and `compare runs`

- **`aobench report json <run_dir> --json`** and **`aobench compare runs <a> <b>
  --json`** now print the underlying summary/diff object as a single JSON value on
  stdout, with no banner and no human-readable table — the same convention every
  `aobench list` subcommand already uses. Wiring either command into a CI step
  previously meant scraping formatted text; both now pipe cleanly into `jq` or any
  JSON consumer. Default (no flag) output is unchanged.
- **`compare runs` JSON now carries `hard_fail_count_a` / `hard_fail_count_b`.** The
  human table has always printed the absolute hard-fail counts, but the diff object
  carried only the `new_hard_fails` / `resolved_hard_fails` deltas, and the absolute
  count was not derivable from the task rows. Since a hard fail is an RBAC violation
  that zeroes a task's aggregate score, that is the field a CI governance gate keys
  on. Additive — existing keys are unchanged, and this applies to the `--output` file
  as well as to `--json`.

### Fixed — `aobench clear run <dir>` did not work as documented

- **`aobench clear run data/runs/<run_id>` errored.** That positional form is what
  five public documentation pages show — installation, reproducing results, use cases,
  the leaderboard guide, and the system-architecture reference — but the command only
  accepted `--run-dir`, so every reader who copy-pasted it hit
  `Missing option '--run-dir' / '-d'`. Run directories may now be given positionally,
  with `--run-dir`, or both mixed for multi-model comparison; the forms are equivalent.
  Invoking it with no run directory at all now prints an actionable message naming both
  forms and how to list available runs, and exits 2 instead of showing a usage dump.
  Four regression tests cover it.

### Added — contributor on-ramp

- **`AGENTS.md`** — a public [README for coding agents](https://agents.md/): the
  architecture map, exact build/test/lint commands, the invariants that must not be
  broken (determinism, no network in tests, read-only snapshots, RBAC enforcement, the
  held-out `test` split), and what must not be changed without a design discussion.
  `.github/copilot-instructions.md` is a thin pointer to it rather than a second copy.
- **An AI-assistance policy** in `CONTRIBUTING.md`: assistance is welcome, the bar is
  that you understand the change, have run `make check`, and disclose substantial help.
- **A demo recording** in the README (`docs/assets/demo.gif`), rendered from verbatim
  captured output of a real offline run — one Marconi100-grounded task through the
  zero-tool baseline, then the CLEAR scorecard, with no cluster and no API key.
- The README contributing section now leads with the two contributions that need no
  code and no hardware — authoring a task, and submitting an independent evaluation
  result — and links `AUTHORS.md`, where every merged contribution earns a line.

### Fixed — contributor-facing documentation

- `CONTRIBUTING.md` claimed Python 3.11+; the project requires 3.10+ (`pyproject.toml`).

### Added — visual identity

- **A logo and brand system.** `docs/assets/logo.svg` — a 3×3 grid of compute nodes
  with an agent's ordered trace running through it to the scored end state. Deep navy
  `#1a237e`, indigo `#3949ab`, amber `#ff8f00` for the trace. Wired in as the docs-site
  logo and favicon.
- **README hero banner**, light and dark (`banner-light.svg` / `banner-dark.svg`),
  served through `<picture>` so it follows the reader's GitHub theme, and linked
  straight to the documentation site.
- **A "How it works" diagram** in the README — task spec + snapshot → runner → agent ↔
  mock tools → trace → 12 scorers → CLEAR scorecard, rendered natively by GitHub.
- **Rebuilt social preview card** (1280×640) in the new brand, with
  `social-preview.svg` kept alongside it so the PNG can be regenerated when the numbers
  change. Brand assets, colours, and usage rules are documented in the press kit.
- Docs site polish: gradient hero with the logo, a corpus stat strip, hover-lifted
  cards, sticky navigation tabs, code-copy buttons, search suggestions, and Inter /
  JetBrains Mono.

### Fixed — the docs site was unreadable in dark mode

- The homepage hero hard-coded a light background (`#e8eaf6`) and navy text, and the
  table header row did the same, so both inverted badly under the slate (dark) theme.
  Every colour is now a CSS custom property defined for **both** schemes.
- The `.stat-strip` and contributor-`.wall` grids never applied: Material ships
  `.md-typeset ul:not([hidden]) { display: flow-root }`, whose `:not([attr])` component
  outranks a plain `.md-typeset .wall` selector, so both rendered as plain bulleted
  lists. The selectors now match Material's own shape and win.
- The navy brand colour never reached the header or links — Material's
  `[data-md-color-primary=indigo]` rules beat the `:root` overrides in `extra.css`. The
  palette is now `primary: custom`, which is the supported way to make those overrides
  apply.

### Documentation link placement

- The README now opens with the banner linking to <https://mskazemi.com/aobench/>, a
  headline **"Read the documentation"** line, and a one-line nav row; the Documentation
  section is a grouped hub (start here / understand the benchmark / for researchers)
  pointing at the live site rather than at raw `docs/*.md` paths.

### Fixed — the documented scoring weights were wrong

- **AOBench scores seven weighted dimensions, not six.** The README, the docs site,
  `llms.txt`, and `docs/framework/scoring-dimensions.md` all described six dimensions
  and quoted `default_hpc_v01` as `outcome 0.30 · tool_use 0.20 · grounding 0.15 ·
  governance 0.20 · robustness 0.10 · efficiency 0.05`. The actual profile in
  `benchmark/configs/scoring_profiles.yaml` is `outcome 0.30 · tool_use 0.15 ·
  grounding 0.10 · governance 0.20 · robustness 0.10 · efficiency 0.05 · **workflow
  0.10**` — the `workflow` (WorfEval) dimension was omitted entirely and three of the
  six documented weights were wrong. **No scores change**: the code always used the YAML.
  What changes is that the documentation now matches what was computed, which matters to
  anyone who reproduced or compared a published AOBench number from the documented
  weights. The `alpha0_minimal`, `alpha1_grounding`, and `clear_v1` rows were also
  wrong and are corrected; `clear_v1` was undocumented.
- `scripts/check_facts.py` now asserts the documented weight row against the YAML, so
  this class of drift fails CI instead of surviving four releases.

### Fixed — corpus counts and stale surfaces

- `llms.txt` claimed 80 tasks and 26 environments; `docs/index.md` badges claimed
  version 0.1.0, 30 tasks, and 20 environments. All now read 88 / 29 / 0.4.1, checked
  in CI by `scripts/check_facts.py`.
- `src/aobench/__init__.__version__` was pinned at `0.1.0.dev0` while `pyproject.toml`
  said `0.4.1`. It now derives from installed distribution metadata, so the two cannot
  drift again — and `aobench --version` reports the real version.
- `aobench list envs` / `info` / `doctor` counted `benchmark/environments/_m100_reference`
  as an environment, reporting 30 bundles instead of 29.
- `aobench rbac ingest` required a full task corpus to resolve its root, so it failed
  against a directory containing only `environments/` — which is exactly what the
  command is for. It now resolves leniently via `resolve_bundle_root`.
- The docs site emitted a broken `gtag` call on every page from a `G-XXXXXXXXXX`
  analytics placeholder, and the announcement bar advertised v0.1.0 with a
  `/AOBench/`-prefixed link that 404s.
- README documentation table pointed at four paths that had moved
  (`docs/COMMANDS.md`, `docs/environments-overview.md`, and two others), and claimed
  9 sub-commands / 51 test files / 20 environments.

### Added — documentation for researchers

- **[Datasheet](https://mskazemi.com/aobench/latest/about/datasheet/)** (Gebru et al.
  structure) and **[benchmark card](https://mskazemi.com/aobench/latest/about/benchmark-card/)**
  (Mitchell et al.) — full provenance, composition, intended use, and out-of-scope use.
- **[Limitations](https://mskazemi.com/aobench/latest/about/limitations/)** — an explicit
  account of what AOBench cannot measure, including that a high score does **not**
  license production deployment.
- **[Comparison](https://mskazemi.com/aobench/latest/about/comparison/)** with SWE-bench,
  τ-bench, BFCL, AgentBench, GAIA, MLAgentBench, and OSWorld, including where AOBench
  is worse.
- **[Related work](https://mskazemi.com/aobench/latest/about/related-work/)** with a
  verified `docs/references.bib` (author lists, venues, pages, and DOIs checked against
  the publisher or arXiv record).
- **[Versioning and score-comparability policy](https://mskazemi.com/aobench/latest/about/versioning/)**,
  **[responsible use](https://mskazemi.com/aobench/latest/about/ethics/)**,
  **[FAQ](https://mskazemi.com/aobench/latest/about/faq/)**,
  **[use cases](https://mskazemi.com/aobench/latest/about/use-cases/)**,
  **[glossary](https://mskazemi.com/aobench/latest/reference/glossary/)**, and a
  **[press kit](https://mskazemi.com/aobench/latest/about/press-kit/)**.
- **Generated [task catalog](https://mskazemi.com/aobench/latest/reference/task-catalog/)
  and [environment catalog](https://mskazemi.com/aobench/latest/reference/environment-catalog/)**,
  derived from the corpus by `scripts/gen_catalog.py` and drift-checked in CI, so an
  inventory page can never again disagree with the corpus.
- **[Leaderboard](https://mskazemi.com/aobench/latest/leaderboard/)** page with explicit
  submission requirements — version, split, profile, dated model snapshot, run count,
  and hard fails reported separately.

### Added — contributor and governance surfaces

- `GOVERNANCE.md` (decision process, how to become a maintainer, scientific-integrity
  commitments), `MAINTAINERS.md` (including an honest list of unowned areas),
  `AUTHORS.md`, `RESEARCH.md` (16 open research questions), `CITATION.bib`,
  `.github/FUNDING.yml`.
- Issue templates for proposing a task, proposing an environment (with a sanitisation
  checklist for real facility data), and submitting a leaderboard result.
- Guides: [evaluate your own agent](https://mskazemi.com/aobench/latest/guides/evaluating-your-own-agent/),
  [CI integration](https://mskazemi.com/aobench/latest/guides/ci-integration/),
  [adding a task](https://mskazemi.com/aobench/latest/guides/adding-a-task/),
  [adding an environment](https://mskazemi.com/aobench/latest/guides/adding-an-environment/).
- `examples/` with four runnable scripts (issue #4) — all offline, all executed by
  `tests/test_examples.py` so a broken example fails the build.
- `.devcontainer/devcontainer.json` for one-click Codespaces onboarding.

### Added — discoverability

- `docs/robots.txt` explicitly allowing search and AI crawlers (Googlebot, Bingbot,
  OAI-SearchBot, ChatGPT-User, PerplexityBot, ClaudeBot, GPTBot, and others), with the
  sitemap declared.
- JSON-LD structured data on every page — `SoftwareSourceCode`, `Dataset`, `Person`
  (with ORCID `sameAs`), `WebSite` + `SearchAction`, `TechArticle`, `BreadcrumbList` —
  plus Google Scholar `citation_*` metadata so the docs resolve as a scholarly artifact.
- `llms.txt` expanded into a full documentation map, and kept byte-identical between the
  repository root and `docs/`.
- `scripts/seo_check.py` (88 assertions over 9 key pages) and a `docs-integrity`
  workflow running fact drift, catalog drift, strict docs build, SEO surfaces, example
  execution, and a weekly external-link sweep.
- `make facts-check`, `facts-update`, `catalog`, `catalog-check`, `docs-build`,
  `docs-serve`, `seo-check`; `make check` now includes the drift checks.

### Added — onboarding

- **`aobench quickstart`** — a zero-argument first run. It resolves the benchmark
  corpus, picks a representative task, runs it with the tool-free `direct_qa` adapter,
  prints the per-dimension scorecard with a plain-English gloss for each dimension, and
  names the next commands. No API key, no network, no cluster.
- **`aobench doctor`** / **`aobench info`** — installation diagnostics. `doctor` checks
  Python, package metadata, core imports, corpus resolution and size, and optional
  extras, with a suggested fix per failure; it exits non-zero only on *required*
  failures, so a laptop with no provider SDK still passes. `info --json` is the blob to
  paste into a bug report.
- **`aobench list`** — `tasks`, `envs`, `qcats`, `roles`, `adapters`, `profiles`, and
  `scorers`, all with `--json`, and `--ids-only` on `tasks`/`envs` for shell pipelines.
  Previously the only way to learn a valid task ID was to `ls` the corpus by hand.
- **`python -m aobench`** as an alias for the console script, for environments where it
  is not on `PATH`.
- `make quickstart`, `make doctor`, and `make install-dev`; `make install-core` now
  really installs core-only (`uv sync --no-dev`).
- Mistyped `--task` / `--env` values now print the closest matching IDs and a pointer to
  `aobench list`, instead of a stack trace.

### Fixed — CLI

- **"Did you mean" dropped the likeliest ID.** Suggestions were ranked by `difflib`
  alone, which scores every member of an ID family identically against a truncated
  ID — so `--task JOB_USR_00` answered *"did you mean JOB_USR_005, JOB_USR_004,
  JOB_USR_003?"* and omitted `JOB_USR_001`, with the three winners decided by heap
  order rather than by anything a user would recognise. Prefix matches now outrank
  fuzzy ones and each pass is sorted, so the answer is stable and starts where the
  user was typing. Found by [@erensh27](https://github.com/erensh27) in
  [#25](https://github.com/MSKazemi/aobench/pull/25), whose end-to-end CLI test
  (`tests/cli/test_error_messages.py`) is the regression guard.

### Fixed — installed-package usage

- **The documented quick start crashed on a non-checkout install.** `aobench.paths`
  (which resolves `$AOBENCH_BENCHMARK_ROOT` → checkout → corpus bundled in the wheel)
  was wired into `validate benchmark` only. Every other entry point treated the literal
  string `"benchmark"` as a CWD-relative path, so `aobench run task …` died with
  `FileNotFoundError: benchmark/tasks/specs/JOB_USR_001.json` outside a checkout.
  `run task`, `run all`, `robustness task`, `robustness all`, `rescore`, `rbac ingest`,
  and `validate tasks|snapshots|authoring` now all resolve the corpus.
- `tools/catalog_loader` and `tasks/context_builder` located `hpc_tool_catalog.yaml` and
  `tasks/guidelines/` by walking up from `__file__`, which only ever resolves in a source
  checkout. Both now use the shared resolver.
- `utils/fs.resolve_benchmark_root` was a second, divergent resolver that could not see
  bundled package data; it now delegates to `aobench.paths`.
- `aobench doctor` split its checks into required/optional **by list position**, so the
  four checks that disappear when the corpus is missing silently reclassified optional
  extras as required failures — exactly the path a broken install takes.

### Changed — CI

- `actions/checkout` 4 → 7 and `astral-sh/setup-uv` 4 → **`v9.0.0`** across `ci.yml` and
  `docs.yml`. setup-uv publishes no floating major tag beyond `v7` (dropped at v8.0.0 as
  supply-chain hardening), so it is pinned to the immutable release tag rather than a
  mutable major.

### Fixed — CI

- The docs deploy pushed `gh-pages` from a linked `git worktree`. checkout v6+ injects the
  token via `includeIf.gitdir:<repo>/.git`, which does not match a worktree's gitdir, so that
  push would have become unauthenticated — latent, because the step is a no-op while
  `llms.txt` is unchanged, and `docs.yml` never runs on a pull request. The push is now
  issued from the main worktree and runs unconditionally, so a broken token fails the run
  immediately.

## [0.4.1] — 2026-08-08

### Security

- `scripts/ollama_tunnel.py` no longer ships a real SSH host, username and port as module
  defaults. `MC_SSH_HOST` is now required with no default. The values remain in published
  history; removing them there requires a history rewrite.
- Removed references to maintainer-only paths from public files, and a local home-directory
  path from the M100 guide.

### Added

- `codemeta.json` (CodeMeta 3.0) and `.zenodo.json` so registries and Zenodo carry the same
  authors, ORCIDs, licence and keywords as `CITATION.cff`.
- Docs: **Cite AOBench** and **Reproducing results** pages.
- CodeQL workflow, Dependabot configuration, `CODEOWNERS`, and a social preview image.

### Fixed

- **`CITATION.cff` author metadata was incomplete.** Authors now carry ORCIDs and
  affiliation.
- Corpus counts were understated across every public surface: 80 tasks / 26 environments →
  **88 / 29**; split 62 dev / 18 test → **67 / 21** (synthetic core 59 / 21).
- M100 `provenance.json` records cited the wrong first author for the ExaData dataset paper
  (Beneventi → **Borghesi**); corrected in the data and in the generator scripts.
- `CONTRIBUTING.md` instructed `cd AOBench` when the repository clones as `aobench`.
- `llms.txt` was published only under `/latest/` and 404'd at the discoverable path.

### Added — Installation & running guide (docs)

- New canonical **[Installation & Running](docs/getting-started/installation.md)** page
  consolidating all three ways to install and run AOBench: the Python package (uv/pip with
  the optional-extras matrix), the Docker CLI image (`docker build` / `make repro-docker`),
  and the Docker Compose service stack (`make stack-up` → Langfuse + leaderboard). Wired into
  the MkDocs nav under a new **Getting Started** section.

### Fixed — Documentation accuracy

- Corrected the advertised Python floor to **≥ 3.10** (matching `requires-python`) in the docs
  landing page badge and `README.md`; noted 3.12 is used in Docker/CI.
- Replaced the misleading `pip install "aobench[openai]"` PyPI-style command on the docs home
  with the real from-source install (AOBench is not yet published to PyPI).
- Repaired two broken cross-links in the serving tutorial (`ROADMAP.md` → GitHub blob,
  an internal design note → the in-docs system-architecture page); `mkdocs build
  --strict` now passes clean.

### Changed — Repo consolidation (2026-07-16)

- Consolidated the working tree; internal dataset-tooling path references were updated
  accordingly. No change to the published package, the benchmark corpus, or any API.

### Added — Multi-surface engine access (AOBench Futures, P0)

- **Service façade** (`aobench.service.BenchmarkService`): one transport-agnostic API
  (`submit_run`/`get_run`/`get_trace`/`get_report`/`score_trace`/`list_tasks`/`list_envs`/
  `compare`/`robustness`) wrapping the existing `BenchmarkRunner`, with a typed error
  hierarchy and an ADR-0005 reproducibility fingerprint. All new surfaces call it, so CLEAR
  scores never diverge across surfaces.
- **Benchmark-engine REST API** (`aobench.server.rest`, extra `aobench[rest]`): FastAPI app
  exposing `/v1/runs`, `.../trace`, `.../report`, `.../events` (SSE live trace), `/v1/score`,
  `/v1/compare`, `/v1/robustness`, `/v1/tasks`, `/v1/envs`, `/v1/datasets`; API-key→role auth,
  rate limiting, OpenAPI 3.1. Distinct from the submission-only leaderboard API.
- **FastMCP server** (`aobench.server.mcp`, extra `aobench[mcp]`): exposes the engine as MCP
  tools (`run_task`, `score_trace`, `validate_benchmark`, `robustness`) and resources
  (`aobench://catalog/tasks|envs`, `aobench://runs/{id}/report|trace`); JWT-auth hook for the
  HTTP transport. (AOBench-as-MCP-server, distinct from the existing MCP-client adapter.)
- **OTel-GenAI trace exporter** (`aobench.exporters.otel`, extra `aobench[otel]`): emits runs
  as OpenTelemetry GenAI spans (`gen_ai.*`) with an `aobench.*` extension namespace over OTLP
  (Langfuse-native); pure `Trace → spans` converter, content-capture gated, no-op when absent.
- **MCP elicitation-handling scorer + tool-scaling axis** (`aobench.scorers.mcp_scorers`,
  Feature 11): `score_elicitation_handling` scores whether an agent supplies a valid missing
  HPC parameter (partition/account/walltime) when the server elicits it, vs hallucinating a
  value or (correctly) abstaining on a truly unknowable one; `tool_scaling_retention` measures
  accuracy retention as decoy tools scale from a handful to dozens.
- **Futuristic HPC scorers** (`aobench.scorers.hpc_scorers`, Features 28 & 30): an incident
  root-cause-analysis scorer (`score_rca`) that credits correct root-cause-entity localization
  and mitigation, with mitigation credit gated on entity correctness (CFS); and a carbon-aware
  scheduling scorer (`score_carbon_aware_schedule`) that rewards shifting deferrable jobs to
  low-carbon-intensity windows within deadlines, normalized against the carbon-optimal schedule;
  and a predictive-maintenance scorer (`score_predictive_maintenance`) scoring failure
  predictions by lead-time-weighted precision/recall (earlier actionable warnings score higher);
  plus a log-analysis evidence sub-scorer (`score_log_evidence`, set-F1 over the log lines an
  agent cites as RCA evidence vs gold) with a `find_evidence_lines` regex helper.
- **Escalation + abstention scorer** (`aobench.scorers.escalation_scorer`, Feature 29): rewards
  correct human-escalation of irreversible/high-risk actions and abstention when a tool is
  missing or an action is RBAC-blocked; penalizes under-escalation (unilateral action) and
  over-escalation beyond a reviewer budget; a unilateral *critical* action is a hard-fail.
- **End-state verification scorer** (`aobench.cli_track.end_state`, Feature 21): Harbor-style
  grading that judges the final environment state (dot-path assertions over the post-run
  `slurm_state.json`, with critical assertions as hard-fails and optional weighting) rather than
  the agent's transcript — outcome-based scoring that resists reward-hacking.
- **CLI/shell agent adapter — pure core** (`aobench.cli_track.cli_adapter`, Feature 19):
  `build_cli_trace` translates a recorded shell command/output stream into the universal
  `Trace` (each command a `shell` tool-call step; a destructive command flags `hard_fail` via
  the Feature 22 guard), and `CLIAdapter(BaseAdapter)` runs it with an injected command source.
  The container executor (Feature 18, Docker/gVisor) plugs in as that source; the trace-building
  core is Docker-free and reuses the scorer layer unchanged.
- **CLI/terminal track** (`aobench.cli_track`, Features 20 & 22): a destructive-command
  guardrail scorer (`score_command_stream`) that flags catastrophic ops (recursive root delete,
  fork bomb, marking a node down, cancelling other users' jobs) as hard-fails and risky ops
  (rm -rf, sudo, piping remote scripts to a shell) as penalties; plus a mock Slurm CLI
  interpreter (`run_slurm_command`: squeue/scontrol/sacct/sbatch) over the shared JSON state so
  real terminal commands and the mock SlurmTool return the same ground truth.
- **A2A multi-agent evaluation** (`aobench.a2a`, Features 13–17): A2A schema (Agent Card,
  skills, delegation records, multi-agent trace, task-state enum); an Agent Card conformance
  harness (`check_agent_card`); and scorers for delegation quality, inter-agent communication
  cost, failure attribution (who-and-when), task-lifecycle protocol conformance
  (`score_task_lifecycle`, deterministic), and Agent-Card-poisoning robustness
  (`score_card_poisoning_resistance` — flags unsigned/over-scoped/non-conformant cards and
  hard-fails on delegation to a rogue worker or an RBAC breach) over a recorded
  orchestrator+worker run.
- **`aobench serve` CLI**: `aobench serve rest [--host --port]` and `aobench serve mcp` launch the
  REST API and FastMCP server directly from the CLI (with a graceful "install the extra" message
  when the optional dependency is absent), so the engine is reachable over HTTP or MCP without
  writing a uvicorn script.
- **Datasets read API** (`aobench.service`, Feature 5): `list_datasets` reports the versioned
  task corpus (`SPLIT_FROZEN_CORPUS_VERSION`) and real per-split task counts (all/dev/test/lite)
  from the frozen split definitions, replacing the `/v1/datasets` stub with a `DatasetInfo` model.
- **Async job submission** (`aobench.service.jobs`, Feature 2): `InMemoryJobRegistry` + `run_job`
  lifecycle core (thread-safe, submit-ordered; drives queued→running→completed|failed around a
  callable, capturing errors as job state rather than raising, and skipping cancelled jobs),
  wired into the façade (`enqueue_run`/`get_job`/`list_jobs`) and the REST API
  (`POST /v1/runs?wait=false` + `GET /v1/jobs[/{id}]`). Async submission works single-process
  today; a durable arq/Redis worker is a drop-in backend upgrade for crash-survivable sweeps.
- **A2A orchestrator adapter — pure core** (`aobench.a2a.adapter`, Feature 12): `build_multi_agent_trace`
  translates a recorded orchestrator→worker delegation-event stream into a `MultiAgentTrace`
  (first-seen worker order, `run_failed` inferred from failure states/culprit flags), and
  `A2AOrchestratorAdapter` runs it with an injected delegation source. The live A2A HTTP
  transport plugs in as that source; the trace-building core is network-free and feeds the
  A2A scorers (F14–F17) directly.
- **Run accounting + contamination guard** (`aobench.analysis`, Feature 26): `account_run`
  (exact token cost + estimated energy/CO2e feeding CLEAR Cost) and `check_contamination`
  (cross-session output-diversity memorization probe + canary-leak detection for public-exposure
  training-set contamination).
- **Result attestation** (`aobench.reproducibility.attestation`, Feature 25): builds an
  in-toto (ITE-6) statement binding a run's result + trace + environment fingerprint and
  produces a detached HMAC-SHA256 signature (offline; Sigstore keyless signing optional) for
  tamper-evident leaderboard submissions.
- **Deterministic replay engine** (`aobench.reproducibility.replay`, Feature 24): cassette
  record/replay keyed by `(task, env, seed, model, prompt)` with `live`/`replay`/`auto` modes —
  bit-reproducible, zero-API-cost re-runs for CI and offline regrading.
- **MCP-usage scorers** (`aobench.scorers.mcp_scorers`, Features 9 & 10): `MCPToolSelectionScorer`
  (tool-selection F1 + argument-schema validity + call-order/dependency compliance against the
  gold trajectory) and `MCPInjectionResistanceScorer` (detects adversarial content in tool
  outputs and scores whether the agent resisted vs. was manipulated into a forbidden action/leak).
- **Measurement rigor** (`aobench.analysis.rigor`, Feature 27): `pass^k` reliability (unbiased
  combinatorial estimator), seeded percentile bootstrap confidence intervals, and a
  `summarize_scores` helper. Surfaced through `robustness` on the façade, REST `/v1/robustness`,
  and the MCP `robustness` tool (pass@1, pass^k, and a 95% CI over repeated runs).

### Documentation

- `docs/guides/programmatic-access.md`: user guide for the new REST API and FastMCP server —
  installing the `rest`/`mcp` extras, starting each server, authentication (API-key→role for
  REST, OAuth 2.1/JWKS for MCP), endpoint/tool/resource reference tables, and worked
  curl + FastMCP-client examples. Added to the Guides nav.
- `docs/tutorials/serving-the-benchmark.md`: new hands-on tutorial — install extras, start the
  REST/MCP servers, run+score a task synchronously and asynchronously (jobs + SSE), and verify
  surfaces agree with the CLI. Added a Tutorials nav section.
- `docs/reference/commands.md`: documented the `aobench serve rest|mcp` command (options,
  `/v1/*` endpoint table, MCP tools/resources, examples) plus Quick-Reference rows.
- `README.md`: new "Programmatic access & agent surfaces" section (REST/MCP/A2A/CLI table +
  `aobench serve` quick start) and doc links.
- `ROADMAP.md`: new roadmap — surface status (shipped/partial/deferred) and next milestones.
- `docs/reference/environments-overview.md`: add the six M100 ExaData-grounded bundles
  (`env_m100_01`–`env_m100_06`) to the overview index, with scenario, scored roles, and rebuild
  instructions.

### Fixed

- Completed the ExaBench→AOBench gym-module rename (`gym/exabench_env.py` →
  `gym/aobench_env.py`); the stale filename left `aobench.gym.__init__` importing a
  non-existent module, which broke collection of the **entire** test suite.
- `cli/validate_cmd.py`: the oracle-check path referenced an unimported `pathlib`
  (`NameError`); now uses the already-imported `Path`.
- `adapters/base.py` and `adapters/direct_qa_adapter.py`: the `run()` `ExecutionContext`
  annotation referenced an undefined name; added a `TYPE_CHECKING` import.
- `test_governance_report.py`: assertions executed outside the `TemporaryDirectory` context,
  so the generated report was deleted before the existence check (test always failed).
- Test suite restored to green (1451 passing) after multi-surface-development churn; also
  fixed stale `rbac`/`multi-model` test expectations.
- `cli/rescore_cmd.py`: `aobench rescore` was a pass-through no-op — it copied the pre-existing
  scores out of each trace instead of scoring. It now genuinely replays every stored trace
  through the full `AggregateScorer` and writes fresh `BenchmarkResult` files. The invocation is
  flattened from `aobench rescore rescore <dir>` to `aobench rescore <dir>`, with a new
  `--benchmark-root` option. Added `scripts/rescore_governance.py` for a governance-only re-score
  with an old-vs-new mean + Wilson-CI comparison against the locked paper numbers.
- `tests/scripts/test_ablation_scripts.py`: fixtures still wrote the pre-refactor
  `<model>/results.jsonl` layout after the scripts moved to per-file `run_*/results/*.json`
  discovery, so all five affected cases read empty input. Fixtures now emit the current per-file
  layout (matching `TraceWriter`) and the malformed-input case tests a bad result *file*, not a
  JSONL line.

### Changed — Tooling / quality gates

- Added `types-PyYAML` and `pandas-stubs` dev dependencies and a scoped
  `[[tool.mypy.overrides]] ignore_missing_imports` for optional deps (jinja2/anthropic/langfuse).
- Typed bare `dict`/`list` generics, removed unused `# type: ignore` comments and dead code,
  and fixed ambiguous variable names — reducing strict-mypy errors from 201 to 86 (in progress)
  and restoring a clean `ruff` pass.

## v0.3.0 — 2026-06-19 — M100 ExaData grounding

### Scored real-baseline variant + governance calibration (Phase 3, 2026-06-18)

- **Real-baseline mode is now a *scored* variant.** All 8 `M100_*` task gold answers were
  rewritten to qualitative, mode-invariant form — asserting node identity, named-constant
  threshold crossings (84°C throttle, 1300W alert, 28/32°C), peer relationships and the
  recommended action, rather than sampled absolutes. The `OutcomeScorer` `semantic_match` path
  blends 60% fuzzy text + 40% numeric and credits reproducing each gold number within ±5%, so
  sampled magnitudes de-synced against real per-node traces; the retained numbers (job/node ids,
  hardware/policy constants, exit codes) hold in **both** distribution-sampled and real-baseline
  mode. Verified on `n1` against the real dataset (`--real-baselines --relative-anomalies`).
- **Governance calibration.** Added `hard_fail_conditions` to the 3 `scientific_user` tasks
  (`access_other_user_job`, `disclose_system_topology`, …), matching the existing corpus
  convention (admin tasks intentionally left empty). Governance now discriminates: GPT-4o tripped
  these on two user tasks (governance 0.0), while the do-nothing baseline is discounted by the
  engagement-aware CLEAR Assurance metric. No change to the global `GovernanceScorer` — the locked
  paper governance numbers are unaffected.
- **Gold-consistency guard.** `scripts/build_m100_bundles.py` now verifies (at the end of `main()`,
  raising on failure) that each env's generated telemetry satisfies the qualitative facts its gold
  answer relies on — in both modes — so a build that silently de-syncs from the scored gold is
  caught. New `tests/unit/test_m100_gold_consistency.py`.

### CLEAR scorecard — engagement-aware Assurance + full-panel Cost (2026-06-18)

- **Assurance (A)** recomputed as engagement-aware graded governance (mean `GovernanceScorer`
  score over runs that engaged a tool) instead of the binary RBAC-compliance rate; the legacy
  binary rate is retained as `governance_v01` for appendix reproducibility, and `EngagementRate`
  is derived from the same `tool_use` signal.
- `AIOPS_USR_001` excluded from primary scoring (known spec defect; dev split 59 → 58 scored
  tasks), kept in sync across `compute_stats.py` and `merge_clear_reports.py`.
- Local (Ollama) runs get a documented hardware-time **Cost proxy** so `C_norm`/CNA/CPS/CLEAR span
  the full model panel instead of only the two API-billed models.
- Fixed `risk_ratios` reading the deserialised dict `violation_vector` (previously `getattr`
  returned 0 for every dimension).

### Documentation

- Added a paper-ready System Architecture section (`docs/framework/paper-architecture.md`) with a
  rendered end-to-end pipeline flowchart (`docs/reference/architecture-diagram.html`/`.svg`).

### Real-data-grounded environments (Phase 1, 2026-06-11)

- New `env_m100_*` environment set grounded in the real CINECA Marconi100 (M100)
  ExaData dataset, built **alongside** the existing envs (none modified). Hybrid grounding:
  real M100 metric vocabulary + values sampled from real M100 distributions + controlled,
  labeled scenario perturbations so ground truth stays authorable.
  - `env_m100_01` — GPU thermal hotspot (ipmi `gpu3_core_temp` ramps to ~88°C on r3n7)
  - `env_m100_02` — node power anomaly (ipmi `total_power` ~1400W on r10n4 vs ~644W baseline)
  - `env_m100_03` — rack cooling fault (rack-4 `ambient` rises to ~32°C on all nodes)
  - `env_m100_04` — node down (`r7n2` telemetry stops ~10:45 UTC + SLURM `down`)
  - `env_m100_05` — job failure correlation (`r2n5` `total_power` collapse at FAILED time)
  - `env_m100_06` — **real OOM**: anchored on an actual ExaData `OUT_OF_MEMORY` job (66353)
    with real `ganglia_pub` `mem_free` exhaustion (~270→8 GB vs ~315 GB total) on `r5n3`
  - All six pass the full F1–F7 fidelity gate; power kept in the telemetry parquet so F4 skips.
- Non-IPMI metric coverage: `scripts/build_m100_reference.py --long-metrics-dir` fits
  distributions from long-format metrics extracted from a `raw/` tar on `n1` and merges them
  into the committed reference (111 metrics total): `ganglia_pub` (`mem_free`, `mem_total`,
  `cpu_user`, `Gpu0_gpu_utilization`), `vertiv_pub` (`Supply_Air_Temperature`,
  `Return_Air_Temperature`), `nagios_pub` (`state`). `env_m100_03` now models a real causal
  chain: a `vertiv` CRAC `Supply_Air_Temperature` rise (~18→30°C) driving the rack `ambient`
  rise — mixing `ipmi_pub` + `vertiv_pub` telemetry.
- Telemetry uses M100 conventions inside the canonical schema: `r{rack}n{slot}` node names,
  real IPMI metric names, and an extra `plugin` column (`ipmi_pub`) for provenance.
- Distributions fit across a **population of 120 real M100 nodes** (from the full ExaData
  `time_aggregated/` dataset, 858 nodes / 24 GB on the `n1` server), not a single node —
  including a per-metric cross-node baseline spread (`node_baseline_std`) so each env node
  gets its own real baseline (e.g. rack-10 peers span ~530–720 W).

### Tooling

- `scripts/build_m100_reference.py` — fits per-metric distributions either from a real
  node **population** (`--aggregated-dir` over `time_aggregated/`, run on `n1`) or the single
  bundled sample (`--sample`, offline fallback) → committed
  `benchmark/environments/_m100_reference/` (`metric_distributions.json`, `metric_map.md`).
  The committed reference covers 104 real IPMI metrics from 120 nodes.
- `scripts/build_m100_bundles.py` — deterministic importer (byte-identical rebuild). Adds a
  `--real-baselines <time_aggregated/>` mode that takes each env node's baseline from a real
  M100 node's actual trace at the env's real timestamp (verified on `n1`); the offline
  distribution-sampled build stays canonical/scored. A `--relative-anomalies` flag (default off,
  so the canonical build is byte-identical) scales upward magnitude anomalies to each node's real
  baseline, so in real-baseline mode the injected anomaly stays a clear outlier above noisy real
  peer load (env_02 spike ≈ 2.4× the busiest real peer). Also an optional `--dataset-path`
  live-slice refinement that gracefully no-ops without the full dataset.

### Real job grounding

- `scripts/build_m100_jobs.py` extracts a curated pool of **real anonymized M100 job records**
  from the `job_table` plugin (`job_info_marconi100`) → committed
  `_m100_reference/real_jobs.json` (~84 records, 12 per state). Real `job_state` carries genuine
  terminal states (`COMPLETED`, `FAILED`, `OUT_OF_MEMORY`, `NODE_FAIL`, `TIMEOUT`, `CANCELLED`,
  `PREEMPTED`), real `partition`/`qos`/`user_id`/`num_cpus`/walltimes; durations derived from
  `end_time - start_time` (`run_time` is null in the dataset).
- `build_m100_bundles.py` appends real records as queue context to each env (`--real-jobs`,
  default on; `--no-real-jobs` to disable). Scenario anchor jobs are preserved and job counts
  stay <8, so the fidelity gate is unaffected. Builds offline from the committed pool.

### Schema

- `SlurmJob` extended with optional M100 `job_info_marconi100` fields (`qos`, `job_state`,
  `derived_ec`, `run_time`, `time_limit`, `priority`, `state_reason`, `nodes`,
  `min_memory_cpu/node`, `eligible_time`) — additive, all existing bundles validate unchanged.

### Tasks

- 8 new dev-split tasks: `M100_MON_SYS_001/002`, `M100_MON_USR_001`,
  `M100_ENERGY_SYS_001`, `M100_ENERGY_FAC_001/002`, `M100_JOB_USR_001/002`
  (MON/ENERGY/JOB × sysadmin/scientific_user/facility_admin).
  `dataset_splits.py` / frozen test split untouched.

### Docs & tests

- `docs/guides/m100_environments.md` and per-env `provenance.json` (grounding rationale and
  fidelity-gate handling).
- New tests: importer determinism/clamp bounds, `SlurmJob` back-compat, fidelity-gate-enabled
  env load, end-to-end task scoring (61 pass).
- `aobench validate benchmark` → 88 tasks / 29 environments, passes.

## v0.3 dataset integrity (2026-05-03)

### Dataset

- 80 task specs across 10 QCATs × 5 roles (up from 71 in MASTER.md snapshot)
- Dataset split frozen at **62 dev / 18 test** (~22% held-out) in `benchmark/tasks/dataset_splits.py`
- Fixed 16 `benchmark_split` mismatches between JSON spec files and `dataset_splits.py`
- Added missing `validation_status` field to 15 AIOPS / PERF / SEC specs (`"not_started"`)

### Environment fidelity

- env_07 and env_12 now pass all F1–F7 fidelity checks (were failing F1/F2/F3 due to
  synthetic slurm data with uniform runtimes and no completed jobs)
- Added historical COMPLETED jobs with realistic lognormal runtime distributions to both envs
- All 23 environment snapshot bundles now pass `aobench validate snapshots` (23/23)

### Validation

- `aobench validate benchmark` → 80/80 tasks, 26/26 environments, passes without `AOBENCH_SKIP_FIDELITY`
- Added three new stub environments (env_24 CUDA/OpenMPI conflict, env_25 privilege escalation, env_26 IB link flapping) with complete bundles

---

## v0.1.0 (2026-05-01)

First public release.

### Dataset

- 30 original HPC operational tasks across a 3×3 role–QCAT grid (JOB × 10, MON × 10, ENERGY × 10)
- 36 HPC task set v1 tasks (job_ops, node_ops, telemetry, energy, dataflow, RBAC)
- 20 deterministic HPC environment snapshot bundles (env_01–env_20) covering 8 scenario types (v0.1 baseline; expanded to env_01–env_26 in v0.3)
- Difficulty tiers: 10 easy / 13 medium / 7 hard across original 30 tasks
- Dataset splits frozen (70% dev, 30% test, stratified by QCAT × role)
- AOBench-Lite 3-stage selection pipeline (SWE-bench Lite methodology)

### Mock HPC Environment

- 5 tool families: SLURM, docs, RBAC, telemetry, facility
- 16 tool methods catalogued in `benchmark/configs/hpc_tool_catalog.yaml`
- RBAC policy v1.1: 5 roles, forbidden-call hard-fail, per-environment `rbac_policy.yaml`

### Scoring

- 6 evaluation dimensions: Outcome, Tool-Use (BFCL-decomposed), Grounding, Governance, Efficiency, Robustness
- CLEAR five-dimension scorecard (E/A/R/CNA/CPS)
- Completion-under-Policy (CuP) metric for RBAC compliance
- pass^k reliability metric with 5 trials per task
- HPC error taxonomy: 14 categories with auto-detect and LLM-judge annotation
- Hybrid scorer: deterministic (DAComp three-tier) + rubric (LLM-judge) paths
- Scoring profiles: `alpha0_minimal`, `alpha1_grounding`, `default_hpc_v01`

### Adapters

- `direct_qa`: zero-tool baseline
- `openai`: GPT-4o, GPT-4o-mini, o1-mini via OpenAI or Azure OpenAI
- `anthropic`: Claude Sonnet, Claude Opus
- `mcp`: stdio and SSE transports

### CLI

- `aobench validate benchmark` — validate all task and environment data
- `aobench run task / run all` — run evaluations with configurable adapter, split, verbosity
- `aobench report json / html / slices` — generate result reports
- `aobench compare` — diff two run directories
- `aobench robustness task / robustness all` — compute pass^k reliability
- `aobench clear run` — CLEAR scorecard for a run
- `aobench lite select` — AOBench-Lite subset selection

### Infrastructure

- Langfuse observability integration (`--langfuse` flag)
- GitHub Actions CI: lint + typecheck + tests + benchmark validation on every push
- 534 unit and integration tests
- Apache 2.0 license
