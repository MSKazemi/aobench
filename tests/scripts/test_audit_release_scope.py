"""Fail-closed public metadata selection; no protected corpus payload in tests."""

import json
import sys
from pathlib import Path

import pytest

from scripts.audit_release_scope import ROOT, frozen_test_ids, inventory, main, metadata_plan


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
    assert all(r["environment_shared_with_test"] for r in audit["tasks"])
    assert "environment_shared_with_test" not in plan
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
        # Swap membership without changing dev/test counts; only the frozen
        # membership check can reject this.
        doc["benchmark_split"] = "test"
        path.write_text(json.dumps(doc), encoding="utf-8")
        test_path = specs / "T_TEST.json"
        test_doc = json.loads(test_path.read_text(encoding="utf-8"))
        test_doc["benchmark_split"] = "dev"
        test_path.write_text(json.dumps(test_doc), encoding="utf-8")
    elif fault == "duplicate_key":
        path.write_text(
            path.read_text(encoding="utf-8")[:-1] + ', "task_id": "OTHER"}', encoding="utf-8"
        )
    else:
        doc["environment_id"] = "missing"
        path.write_text(json.dumps(doc), encoding="utf-8")
    messages = {
        "count": "corpus counts",
        "duplicate": "duplicate/mismatched task identity",
        "split": "frozen split",
        "unknown_env": "missing environment",
        "duplicate_key": "duplicate JSON field",
    }
    with pytest.raises(ValueError, match=messages[fault]):
        inventory(tmp_path)


@pytest.mark.parametrize(
    ("fault", "hold"),
    [
        ("rights", "third_party_rights_review"),
        ("partial", "not_scoring_ready"),
        ("blocked", "not_scoring_ready"),
        ("missing_readiness", "not_scoring_ready"),
        ("AIOPS_USR_001", "owner_mismatch_63"),
        ("PERF_USR_001", "owner_mismatch_63"),
        ("unknown_family", "unknown_tool_family_74"),
    ],
)
def test_specific_dev_holds_fail_closed(tmp_path, fault, hold):
    specs = make_fixture(tmp_path)
    path = specs / "T_DEV.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    if fault == "rights":
        provenance = tmp_path / "benchmark/environments/env_01/provenance.json"
        provenance.write_text('{"license":"unknown"}', encoding="utf-8")
    elif fault in {"partial", "blocked"}:
        doc["scoring_readiness"] = fault
    elif fault == "missing_readiness":
        del doc["scoring_readiness"]
    elif fault == "unknown_family":
        doc["allowed_tools"] = ["docs", "inventory"]
    else:
        doc["task_id"] = fault
        path.unlink()
        path = specs / f"{fault}.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    report = inventory(tmp_path)
    dev = next(row for row in report["tasks"] if row["split"] == "dev")
    assert hold in dev["holds"]
    with pytest.raises(ValueError, match="locked or held"):
        metadata_plan(report, [dev["task_id"]])


def test_shared_environment_flag_distinguishes_unshared_dev(tmp_path):
    specs = make_fixture(tmp_path)
    other = tmp_path / "benchmark/environments/env_02"
    other.mkdir()
    (other / "metadata.yaml").write_text("environment_id: env_02", encoding="utf-8")
    path = specs / "T_DEV.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["environment_id"] = "env_02"
    path.write_text(json.dumps(doc), encoding="utf-8")
    facts = tmp_path / "benchmark/BENCHMARK_FACTS.json"
    data = json.loads(facts.read_text(encoding="utf-8"))
    data["environments_total"] = data["environments_synthetic"] = 2
    facts.write_text(json.dumps(data), encoding="utf-8")
    report = inventory(tmp_path)
    assert report["shared_dev_test_environment_count"] == 0
    assert not any(row["environment_shared_with_test"] for row in report["tasks"])


@pytest.mark.parametrize(
    "ids", [["T_TEST"], ["T_DEV", "T_TEST"], ["T_DEV", "T_DEV"], ["UNKNOWN"], ["T_DEV"]]
)
def test_main_rejects_invalid_approved_ids_without_stdout(tmp_path, monkeypatch, capsys, ids):
    make_fixture(tmp_path)
    if ids == ["T_DEV"]:
        # A dev ID can be held independently of its split.
        provenance = tmp_path / "benchmark/environments/env_01/provenance.json"
        provenance.write_text('{"license":"unknown"}', encoding="utf-8")
    approved = tmp_path / "approved.json"
    approved.write_text(json.dumps(ids), encoding="utf-8")
    # Make git provenance succeed even if the CLI accidentally ignores
    # --approved-ids. Otherwise a missing fixture git repo masks the regression.
    monkeypatch.setattr("scripts.audit_release_scope.subprocess.check_output", lambda *a, **k: "")
    monkeypatch.setattr(
        sys, "argv", ["audit_release_scope.py", "--root", str(tmp_path), "--approved-ids", str(approved)]
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "release audit failed:" in captured.err


@pytest.mark.parametrize("ids", [[], ["T_DEV"]])
def test_main_outputs_only_explicit_dev_metadata(tmp_path, monkeypatch, capsys, ids):
    make_fixture(tmp_path)
    approved = tmp_path / "approved.json"
    approved.write_text(json.dumps(ids), encoding="utf-8")
    monkeypatch.setattr("scripts.audit_release_scope.subprocess.check_output", lambda *a, **k: "")
    monkeypatch.setattr(
        sys, "argv", ["audit_release_scope.py", "--root", str(tmp_path), "--approved-ids", str(approved)]
    )
    main()
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "T_TEST" not in captured.out and "MUST_NOT_EXPORT" not in captured.out
    assert [row["task_id"] for row in json.loads(captured.out)["tasks"]] == ids
