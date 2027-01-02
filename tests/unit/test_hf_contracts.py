"""HF-02 contract tests: illustrative metadata only; no held-out IDs or scores."""

import json

import pytest
from pydantic import ValidationError

from aobench.hub.contracts import (
    ComparisonKey,
    CorpusIdentity,
    HubDatasetReleaseManifest,
    HubLeaderboardEntry,
    HubLeaderboardSnapshot,
    HubScoreEvidence,
    HubTaskRecord,
    HubTraceReleaseMetadata,
    canonical_bytes,
    digest,
    group_comparable,
)
from aobench.schemas.result import DIMENSION_NAMES

V = {"schema_version": "1.0.0"}
H = "a" * 64
G = "b" * 40
DATE = "2026-12-31T12:00:00Z"


def corpus(n=2):
    ids = [f"DEMO_{i:03}" for i in range(n)]
    return dict(
        V,
        aobench_version="0.4.1",
        corpus_revision=G,
        split="dev",
        task_ids=ids,
        task_set_sha256=digest(ids),
        environment_manifest_sha256={"demo": H},
        scoring_profile_sha256=H,
    )


def release():
    return dict(
        V,
        corpus=corpus(),
        source_git_sha=G,
        export_code_revision=G,
        files_sha256={"tasks.json": H},
        task_count=2,
        created_at=DATE,
    )


def entry(n=2, model="demo-a"):
    c = corpus(n)
    comparison = dict(
        V,
        corpus=c,
        scoring_profiles=dict.fromkeys(c["task_ids"], "demo-profile"),
        scoring_engine_revision=G,
        scoring_path="deterministic",
        judge_model_revision=None,
        judge_config_sha256=None,
        run_protocol_sha256=H,
        n_runs=1,
        reliability_k=2,
    )
    evidence = dict(
        V,
        comparison=comparison,
        model=model,
        adapter="demo",
        provider="local",
        backend="cpu",
        revision_kind="digest",
        model_revision=None,
        model_digest=H,
        run_ids=[model],
        artifact_sha256={"results.json": H},
        validity_checks={"integrity": True},
        verification_status="maintainer_verified",
        verification_evidence_sha256=H,
        recorded_at=DATE,
    )
    return dict(
        V,
        evidence=evidence,
        aggregate=0.5,
        cup=0.5,
        governance_eng=None,
        engagement_rate=0.0,
        dimensions=dict.fromkeys(DIMENSION_NAMES),
        hard_fail_vectors={model: dict.fromkeys(c["task_ids"], False)},
        mean_cost_usd=None,
        mean_latency_s=None,
        C_norm=None,
        L_norm=None,
        E=0.5,
        A=None,
        R=None,
        clear_score=None,
        normalization_cohort_sha256=None,
    )


def parse(model, data):
    return model.model_validate_json(json.dumps(data))


def test_canonical_release():
    raw = release()
    a = parse(HubDatasetReleaseManifest, raw)
    raw["created_at"] = "2027-01-01T00:00:00Z"
    raw["corpus"]["task_ids"].reverse()
    b = parse(HubDatasetReleaseManifest, raw)
    assert a.fingerprint() == b.fingerprint()
    assert canonical_bytes({"b": 1, "a": None}) == b'{"a":null,"b":1}'
    assert a.corpus.task_set_sha256 == digest(["DEMO_000", "DEMO_001"])


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_git_sha", "c" * 40),
        ("export_code_revision", "c" * 40),
        ("files_sha256", {"tasks.json": "c" * 64}),
    ],
)
def test_manifest_perturbation(field, value):
    raw = release()
    original = parse(HubDatasetReleaseManifest, raw)
    raw[field] = value
    assert parse(HubDatasetReleaseManifest, raw).fingerprint() != original.fingerprint()


@pytest.mark.parametrize(
    "field,value",
    [
        ("task_ids", ["DEMO_000", "DEMO_000"]),
        ("task_set_sha256", "c" * 64),
        ("split", "test"),
        ("schema_version", "2.0.0"),
        ("corpus_revision", "main"),
    ],
)
def test_bad_corpus(field, value):
    raw = corpus()
    raw[field] = value
    with pytest.raises(ValidationError):
        parse(CorpusIdentity, raw)


def test_scope_fail_closed():
    c = parse(CorpusIdentity, corpus())
    c.validate_public_scope(set(c.task_ids), set())
    with pytest.raises(ValueError, match="unapproved or locked"):
        c.validate_public_scope(set(c.task_ids), {c.task_ids[0]})
    with pytest.raises(ValueError, match="unapproved or locked"):
        c.validate_public_scope(set(), set())


@pytest.mark.parametrize(
    "field,value",
    [
        ("verification_status", "verified"),
        ("revision_kind", "mutable_alias"),
        ("validity_checks", {"integrity": False}),
        ("run_ids", ["duplicate", "duplicate"]),
        ("verification_evidence_sha256", None),
        ("provider", ""),
    ],
)
def test_bad_provenance(field, value):
    raw = entry()["evidence"]
    raw[field] = value
    with pytest.raises(ValidationError):
        parse(HubScoreEvidence, raw)


def test_missing_provenance():
    raw = entry()["evidence"]
    del raw["backend"]
    with pytest.raises(ValidationError):
        parse(HubScoreEvidence, raw)


@pytest.mark.parametrize(
    "field,value",
    [
        ("aggregate", 1.01),
        ("cup", -0.1),
        ("mean_cost_usd", -1),
        ("E", float("nan")),
        ("R", 0.0),
        ("A", 1.0),
        ("C_norm", 0.0),
        ("clear_score", 0.5),
        ("hard_fail_vectors", {"demo-a": {"WRONG_TASK": False}}),
        ("dimensions", {"outcome": 0.5}),
    ],
)
def test_invalid_metrics(field, value):
    raw = entry()
    raw[field] = value
    with pytest.raises(ValidationError):
        parse(HubLeaderboardEntry, raw)


def test_nulls_and_measured_zero_are_distinct():
    raw = entry()
    raw["mean_cost_usd"] = 0.0
    x = parse(HubLeaderboardEntry, raw)
    assert x.mean_cost_usd == 0.0
    assert x.mean_latency_s is x.R is x.A is x.clear_score is None


def test_incompatible_cohorts():
    a, b = entry(67), entry(69, "demo-b")
    parsed = [parse(HubLeaderboardEntry, x) for x in (a, b)]
    assert len(group_comparable(parsed)) == 2
    with pytest.raises(ValidationError, match="one compatible"):
        parse(HubLeaderboardSnapshot, dict(V, entries=[a, b], created_at=DATE))


def test_same_size_different_tasks_and_profiles():
    raw = entry()["evidence"]["comparison"]
    first = parse(ComparisonKey, raw).fingerprint()
    raw["scoring_profiles"]["DEMO_000"] = "different"
    assert parse(ComparisonKey, raw).fingerprint() != first
    raw["scoring_profiles"]["WRONG_TASK"] = raw["scoring_profiles"].pop("DEMO_000")
    with pytest.raises(ValidationError):
        parse(ComparisonKey, raw)


def test_snapshot_normalization_identity():
    a, b = entry(), entry(model="demo-b")
    cohort = digest(
        sorted(parse(HubScoreEvidence, row["evidence"]).fingerprint() for row in (a, b))
    )
    a.update(mean_cost_usd=0.1, C_norm=1.0, normalization_cohort_sha256=cohort)
    b.update(mean_cost_usd=0.2, C_norm=0.0, normalization_cohort_sha256=cohort)
    data = dict(V, entries=[a, b], created_at=DATE)
    assert len(parse(HubLeaderboardSnapshot, data).entries) == 2
    a["normalization_cohort_sha256"] = H
    with pytest.raises(ValidationError, match="different cohort"):
        parse(HubLeaderboardSnapshot, data)


def test_historical_row_not_rankable():
    raw = entry()
    raw["evidence"]["verification_status"] = "historical_noncomparable"
    assert group_comparable([parse(HubLeaderboardEntry, raw)]) == {}


def test_schema_roundtrip():
    task = dict(
        V,
        task_id="DEMO_000",
        split="dev",
        environment_id="demo",
        role="researcher",
        qcat="SEC",
        aggregate_weight_profile="demo",
    )
    trace = dict(
        V,
        release_fingerprint=H,
        task=task,
        run_id="demo-a",
        trace_sha256=H,
        redaction_review_sha256=H,
        consent_review_sha256=H,
        recorded_at=DATE,
    )
    for model, raw in [
        (HubTaskRecord, task),
        (HubDatasetReleaseManifest, release()),
        (HubScoreEvidence, entry()["evidence"]),
        (HubLeaderboardEntry, entry()),
        (HubLeaderboardSnapshot, dict(V, entries=[entry()], created_at=DATE)),
        (HubTraceReleaseMetadata, trace),
    ]:
        parsed = parse(model, raw)
        assert parsed == model.model_validate_json(parsed.model_dump_json())
        assert "schema_version" in model.model_json_schema()["required"]
    with pytest.raises(ValidationError):
        parse(HubTaskRecord, dict(task, gold_answer="forbidden"))


@pytest.mark.parametrize(
    "field,value",
    [
        ("scoring_profile_sha256", "c" * 64),
        ("environment_manifest_sha256", {"demo": "c" * 64}),
        ("corpus_revision", "c" * 40),
        ("split", "lite"),
    ],
)
def test_corpus_fingerprint_changes(field, value):
    raw = corpus()
    before = parse(CorpusIdentity, raw).fingerprint()
    raw[field] = value
    assert parse(CorpusIdentity, raw).fingerprint() != before


def test_same_count_substituted_task():
    raw = entry()["evidence"]["comparison"]
    first = parse(ComparisonKey, raw).fingerprint()
    ids = ["DEMO_000", "DEMO_999"]
    raw["corpus"].update(task_ids=ids, task_set_sha256=digest(ids))
    raw["scoring_profiles"] = dict.fromkeys(ids, "demo-profile")
    assert parse(ComparisonKey, raw).fingerprint() != first


def test_judge_provenance_and_protocol():
    raw = entry()["evidence"]["comparison"]
    first = parse(ComparisonKey, raw).fingerprint()
    raw["scoring_path"] = "mixed"
    with pytest.raises(ValidationError, match="pinned judge"):
        parse(ComparisonKey, raw)
    raw.update(judge_model_revision="demo-fixed-snapshot", judge_config_sha256=H)
    assert parse(ComparisonKey, raw).fingerprint() != first


def test_snapshot_content_ignores_order_and_dates():
    a, b = entry(), entry(model="demo-b")
    raw = dict(V, entries=[a, b], created_at=DATE)
    first = parse(HubLeaderboardSnapshot, raw)
    raw["entries"].reverse()
    raw["created_at"] = a["evidence"]["recorded_at"] = "2027-01-01T04:00:00Z"
    second = parse(HubLeaderboardSnapshot, raw)
    assert first.content_bytes() == second.content_bytes()
    assert first.fingerprint() == second.fingerprint()


def test_invalid_artifact_path_and_count():
    raw = release()
    raw["files_sha256"] = {"../tasks.json": H}
    with pytest.raises(ValidationError, match="relative POSIX"):
        parse(HubDatasetReleaseManifest, raw)
    raw = release()
    raw["task_count"] = 3
    with pytest.raises(ValidationError, match="exact task set"):
        parse(HubDatasetReleaseManifest, raw)
