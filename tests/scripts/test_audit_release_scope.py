"""Fail-closed public metadata selection; no protected corpus payload in tests."""

import json
from pathlib import Path

import pytest

from scripts.audit_release_scope import ROOT, frozen_test_ids, inventory, metadata_plan


def test_current_corpus_and_safe_projection():
    audit = inventory(ROOT)
    facts = json.loads((ROOT / "benchmark/BENCHMARK_FACTS.json").read_text(encoding="utf-8"))
    rows = audit["tasks"]
    assert len(rows) == facts["tasks_total"]
    test_ids = frozen_test_ids(ROOT / "benchmark/tasks/dataset_splits.py")
    assert {r["task_id"] for r in rows if r["split"] == "test"} == test_ids
    assert all("locked_test" in r["holds"] for r in rows if r["split"] == "test")
    assert metadata_plan(audit, [])["tasks"] == []
    candidate = next(r for r in rows if not r["holds"])
    plan = metadata_plan(audit, [candidate["task_id"]])
    assert len(plan["tasks"]) == 1
    assert set(plan["tasks"][0]) == {
        "task_id",
        "environment_id",
        "qcat",
        "role",
        "aggregate_weight_profile",
    }
    for row in rows:
        if row["holds"]:
            with pytest.raises(ValueError, match="locked or held"):
                metadata_plan(audit, [row["task_id"]])
    with pytest.raises(ValueError, match="unknown"):
        metadata_plan(audit, ["UNKNOWN"])


def make_fixture(root: Path):
    benchmark = root / "benchmark"
    specs = benchmark / "tasks" / "specs"
    specs.mkdir(parents=True)
    env = benchmark / "environments" / "env_01"
    env.mkdir(parents=True)
    (env / "metadata.yaml").write_text("environment_id: env_01", encoding="utf-8")
    (benchmark / "tasks" / "dataset_splits.py").write_text(
        'TEST_TASK_IDS: list[str] = ["T_TEST"]\n', encoding="utf-8"
    )
    facts = {
        "version": "test",
        "tasks_total": 2,
        "tasks_dev": 1,
        "tasks_test": 1,
        "tasks_m100": 0,
        "tasks_synthetic": 2,
        "environments_total": 1,
        "environments_m100": 0,
        "environments_synthetic": 1,
        "tool_families": ["docs"],
    }
    (benchmark / "BENCHMARK_FACTS.json").write_text(json.dumps(facts), encoding="utf-8")
    for task, split in (("T_DEV", "dev"), ("T_TEST", "test")):
        spec = {
            "task_id": task,
            "benchmark_split": split,
            "environment_id": "env_01",
            "qcat": "DOCS",
            "role": "scientific_user",
            "aggregate_weight_profile": "test",
            "allowed_tools": ["docs"],
            "scoring_readiness": "ready",
            "eval_criteria": {"gold_answer": "MUST_NOT_EXPORT"},
            "query_text": "MUST_NOT_EXPORT",
        }
        (specs / f"{task}.json").write_text(json.dumps(spec), encoding="utf-8")
    return specs


def test_public_plan_excludes_payload_and_locked_identity(tmp_path):
    make_fixture(tmp_path)
    audit = inventory(tmp_path)
    plan = json.dumps(metadata_plan(audit, ["T_DEV"]))
    assert "T_TEST" not in plan and "MUST_NOT_EXPORT" not in plan
    assert audit["shared_dev_test_environment_count"] == 1
    with pytest.raises(ValueError):
        metadata_plan(audit, ["T_TEST"])


@pytest.mark.parametrize("fault", ["count", "duplicate", "split", "unknown_env", "duplicate_key"])
def test_fail_closed_corpus_drift(tmp_path, fault):
    specs = make_fixture(tmp_path)
    path = specs / "T_DEV.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    if fault == "count":
        facts = tmp_path / "benchmark" / "BENCHMARK_FACTS.json"
        data = json.loads(facts.read_text(encoding="utf-8"))
        data["tasks_total"] += 1
        facts.write_text(json.dumps(data), encoding="utf-8")
    elif fault == "duplicate":
        (specs / "duplicate.json").write_text(json.dumps(doc), encoding="utf-8")
    elif fault == "split":
        doc["benchmark_split"] = "test"
        path.write_text(json.dumps(doc), encoding="utf-8")
    elif fault == "duplicate_key":
        path.write_text(
            path.read_text(encoding="utf-8")[:-1] + ', "task_id": "OTHER"}', encoding="utf-8"
        )
    else:
        doc["environment_id"] = "missing"
        path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError):
        inventory(tmp_path)
