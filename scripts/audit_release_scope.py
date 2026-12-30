#!/usr/bin/env python3
"""Read-only HF-01 corpus inventory and fail-closed metadata release plan."""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OWNER_MISMATCH = {"AIOPS_USR_001", "PERF_USR_001"}  # unresolved #63
PUBLIC_FIELDS = ("task_id", "environment_id", "qcat", "role", "aggregate_weight_profile")


def read_json(path: Path):
    def distinct_keys(pairs):
        values = {}
        for key, value in pairs:
            if key in values:
                raise ValueError("duplicate JSON field")
            values[key] = value
        return values

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=distinct_keys)


def frozen_test_ids(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    matches = [
        n.value for n in tree.body
        if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)
        and n.target.id == "TEST_TASK_IDS"
    ]
    if len(matches) != 1 or matches[0] is None:
        raise ValueError("expected exactly one frozen TEST_TASK_IDS definition")
    ids = ast.literal_eval(matches[0])
    if not isinstance(ids, list) or not all(isinstance(x, str) and x for x in ids):
        raise ValueError("frozen test IDs must be a string list")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate frozen test IDs")
    return set(ids)


def inventory(root: Path) -> dict:
    benchmark = root / "benchmark"
    facts = read_json(benchmark / "BENCHMARK_FACTS.json")
    frozen = frozen_test_ids(benchmark / "tasks" / "dataset_splits.py")
    envs = {
        p.name: p for p in sorted((benchmark / "environments").glob("env_*"))
        if p.is_dir()
    }
    if any(p.is_symlink() or not (p / "metadata.yaml").is_file() for p in envs.values()):
        raise ValueError("invalid environment directory or missing metadata")
    rows, seen = [], set()
    for path in sorted((benchmark / "tasks" / "specs").glob("*.json")):
        if path.is_symlink():
            raise ValueError("symlinked task spec")
        spec = read_json(path)
        task_id, env = spec["task_id"], spec["environment_id"]
        if task_id in seen or task_id != path.stem or env not in envs:
            raise ValueError(f"duplicate/mismatched task identity or missing environment: {path.name}")
        seen.add(task_id)
        split = spec["benchmark_split"]
        if split not in {"dev", "test"} or (split == "test") != (task_id in frozen):
            raise ValueError(f"declared split disagrees with frozen split: {task_id}")
        provenance = envs[env] / "provenance.json"
        grounded = env.startswith("env_m100_") or task_id.startswith("M100_") or provenance.exists()
        if env.startswith("env_m100_") and not provenance.is_file():
            raise ValueError(f"missing grounded provenance: {env}")
        holds = []
        if split == "test":
            holds.append("locked_test")
        if grounded:
            holds.append("third_party_rights_review")
        if spec.get("scoring_readiness") != "ready":
            holds.append("not_scoring_ready")
        if task_id in OWNER_MISMATCH:
            holds.append("owner_mismatch_63")
        if set(spec.get("allowed_tools") or ()) - set(facts["tool_families"]):
            holds.append("unknown_tool_family_74")
        # No query, answer, evidence refs, tool arguments or snapshot payload.
        rows.append({
            **{field: spec[field] for field in PUBLIC_FIELDS},
            "split": split,
            "artifact_path": path.relative_to(root).as_posix(),
            "source_class": "grounded_or_nonstandard" if grounded else "synthetic",
            "holds": holds,
        })
    if frozen - seen:
        raise ValueError("frozen test IDs missing from corpus")
    counts = Counter(row["split"] for row in rows)
    measured = {
        "tasks_total": len(rows), "tasks_dev": counts["dev"], "tasks_test": counts["test"],
        "tasks_m100": sum(row["task_id"].startswith("M100_") for row in rows),
        "environments_total": len(envs),
        "environments_m100": sum(env.startswith("env_m100_") for env in envs),
    }
    measured["tasks_synthetic"] = measured["tasks_total"] - measured["tasks_m100"]
    measured["environments_synthetic"] = measured["environments_total"] - measured["environments_m100"]
    if any(facts.get(key) != value for key, value in measured.items()):
        raise ValueError("corpus counts disagree with generated BENCHMARK_FACTS.json")
    shared = {
        row["environment_id"] for row in rows if row["split"] == "dev"
    } & {row["environment_id"] for row in rows if row["split"] == "test"}
    # Internal-only flag: exporters must not infer that an eligible dev
    # task authorizes copying its environment bundle or exposing held-out evidence.
    for row in rows:
        row["environment_shared_with_test"] = row["environment_id"] in shared
    return {
        "schema_version": 1, "scope": "internal audit only; no release authorization",
        "version": facts["version"], "counts": measured,
        "shared_dev_test_environment_count": len(shared),
        "holds": dict(sorted(Counter(h for row in rows for h in row["holds"]).items())),
        "tasks": rows,
    }


def metadata_plan(audit: dict, approved_ids: list[str]) -> dict:
    """Only select explicitly approved, eligible dev metadata. Never emit payload."""
    by_id = {row["task_id"]: row for row in audit["tasks"]}
    if len(set(approved_ids)) != len(approved_ids):
        raise ValueError("duplicate approved ID")
    rows = []
    for task_id in sorted(approved_ids):
        row = by_id.get(task_id)
        if row is None or row["split"] != "dev" or row["holds"]:
            raise ValueError("release selection contains unknown, locked or held tasks")
        rows.append({field: row[field] for field in PUBLIC_FIELDS})
    return {"scope": "metadata plan only; not permission to publish", "tasks": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--approved-ids", type=Path, help="JSON list of IDs approved for a metadata-only plan")
    args = parser.parse_args()
    try:
        audit = inventory(args.root)
        if args.approved_ids:
            ids = read_json(args.approved_ids)
            if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
                raise ValueError("approved IDs must be a JSON list of strings")
            report = metadata_plan(audit, ids)
        else:
            report = audit
        report["source_commit"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=args.root, text=True, encoding="utf-8"
        ).strip()
        report["worktree_dirty"] = bool(subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=args.root, text=True, encoding="utf-8",
        ).strip())
    except (OSError, ValueError, KeyError, SyntaxError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"release audit failed: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
