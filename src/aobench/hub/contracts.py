"""Versioned metadata for Hub artifacts (HF-02), not a scorer or verifier."""

from __future__ import annotations

import hashlib
import json
from pathlib import PurePosixPath
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator
from typing_extensions import Self

from aobench.schemas.result import DIMENSION_NAMES
from aobench.schemas.task import QCat, Role

Text = Annotated[str, StringConstraints(pattern=r"^\S(?:.*\S)?$", min_length=1)]
SHA256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
GitSHA = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]
Score = Annotated[float, Field(ge=0, le=1)]
Nonnegative = Annotated[float, Field(ge=0)]
Count = Annotated[int, Field(ge=1)]
Split = Literal["dev", "lite"]
Status = Literal[
    "submitted",
    "locally_validated",
    "maintainer_verified",
    "rejected",
    "historical_noncomparable",
]


def canonical_bytes(value: object) -> bytes:
    """Project-local canonical JSON: UTF-8, sorted keys, no NaN or trailing LF."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def digest(value: object) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def _unique_sorted(values: list[str]) -> list[str]:
    if len(set(values)) != len(values):
        raise ValueError("duplicate identifiers")
    return sorted(values)


class Contract(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, allow_inf_nan=False, revalidate_instances="always"
    )
    schema_version: Literal["1.0.0"]

    def content_bytes(self) -> bytes:
        return canonical_bytes(self.model_dump(mode="json"))

    def fingerprint(self) -> str:
        return hashlib.sha256(self.content_bytes()).hexdigest()


class HubTaskRecord(Contract):
    """Metadata only; no query, gold/evidence fields or snapshot payload."""

    task_id: Text
    split: Split
    environment_id: Text
    role: Role
    qcat: QCat
    aggregate_weight_profile: Text


class CorpusIdentity(Contract):
    aobench_version: Text
    corpus_revision: GitSHA
    split: Split
    task_ids: Annotated[list[Text], Field(min_length=1)]
    task_set_sha256: SHA256
    environment_manifest_sha256: Annotated[dict[Text, SHA256], Field(min_length=1)]
    scoring_profile_sha256: SHA256

    @model_validator(mode="after")
    def validate_ids(self) -> Self:
        self.task_ids = _unique_sorted(self.task_ids)
        if self.task_set_sha256 != digest(self.task_ids):
            raise ValueError("task-set digest does not match identifiers")
        return self

    def validate_public_scope(self, approved_ids: set[str], locked_ids: set[str]) -> None:
        """HF-01 supplies the reviewed allowlist and independently frozen denylist."""
        ids = set(self.task_ids)
        if ids - approved_ids or ids & locked_ids:
            raise ValueError("unapproved or locked task in release scope")


class HubDatasetReleaseManifest(Contract):
    corpus: CorpusIdentity
    source_git_sha: GitSHA
    export_code_revision: GitSHA
    files_sha256: Annotated[dict[Text, SHA256], Field(min_length=1)]
    task_count: Count
    created_at: AwareDatetime

    @model_validator(mode="after")
    def validate_count(self) -> Self:
        if self.task_count != len(self.corpus.task_ids):
            raise ValueError("task_count differs from exact task set")
        for name in self.files_sha256:
            path = PurePosixPath(name)
            if (
                path.is_absolute()
                or ".." in path.parts
                or path.as_posix() != name
                or name == "."
                or "\\" in name
            ):
                raise ValueError("artifact paths must be canonical relative POSIX paths")
        return self

    def content_bytes(self) -> bytes:
        # The date is audit metadata, not the identity of the bytes.
        return canonical_bytes(self.model_dump(mode="json", exclude={"created_at"}))


class ComparisonKey(Contract):
    corpus: CorpusIdentity
    scoring_profiles: dict[Text, Text]  # exact per-task mapping, not just counts
    scoring_engine_revision: GitSHA
    scoring_path: Literal["deterministic", "rubric", "mixed"]
    judge_model_revision: Text | None
    judge_config_sha256: SHA256 | None
    run_protocol_sha256: SHA256  # includes k, thresholds, seeds and budgets
    n_runs: Count
    reliability_k: Literal[1, 2, 4, 8]

    @model_validator(mode="after")
    def validate_protocol(self) -> Self:
        if set(self.scoring_profiles) != set(self.corpus.task_ids):
            raise ValueError("scoring profiles must cover exactly the task set")
        judge = (self.judge_model_revision, self.judge_config_sha256)
        if self.scoring_path == "deterministic":
            if judge != (None, None):
                raise ValueError("deterministic path must not claim a judge")
        elif None in judge:
            raise ValueError("rubric/mixed scoring needs pinned judge and configuration")
        return self


class HubScoreEvidence(Contract):
    comparison: ComparisonKey
    model: Text
    adapter: Text
    provider: Text
    backend: Text
    # A provider revision is an explicitly evidenced immutable snapshot, not an alias.
    revision_kind: Literal["digest", "provider_revision", "mutable_alias", "unknown"]
    model_revision: Text | None
    model_digest: SHA256 | None
    run_ids: Annotated[list[Text], Field(min_length=1)]
    artifact_sha256: Annotated[dict[Text, SHA256], Field(min_length=1)]
    validity_checks: Annotated[dict[Text, bool], Field(min_length=1)]
    verification_status: Status
    verification_evidence_sha256: SHA256 | None
    recorded_at: AwareDatetime

    @model_validator(mode="after")
    def validate_provenance(self) -> Self:
        self.run_ids = _unique_sorted(self.run_ids)
        if len(self.run_ids) != self.comparison.n_runs:
            raise ValueError("run IDs do not match n_runs")
        if (self.revision_kind == "digest") != (self.model_digest is not None):
            raise ValueError("digest identity requires an exact model digest")
        if self.revision_kind == "provider_revision" and self.model_revision is None:
            raise ValueError("provider revision identity requires a pinned revision")
        if self.verification_status == "maintainer_verified" and (
            not self.rankable() or self.verification_evidence_sha256 is None
        ):
            raise ValueError("maintainer verification requires pinned model, checks and evidence")
        return self

    def rankable(self) -> bool:
        return (
            self.verification_status == "maintainer_verified"
            and self.revision_kind in {"digest", "provider_revision"}
            and all(self.validity_checks.values())
            and self.verification_evidence_sha256 is not None
        )

    def content_bytes(self) -> bytes:
        return canonical_bytes(self.model_dump(mode="json", exclude={"recorded_at"}))


class HubLeaderboardEntry(Contract):
    evidence: HubScoreEvidence
    aggregate: Score | None
    cup: Score | None
    governance_eng: Score | None
    engagement_rate: Score | None
    dimensions: dict[Text, Score | None]
    hard_fail_vectors: dict[Text, dict[Text, bool]]  # run ID → task ID → flag
    mean_cost_usd: Nonnegative | None
    mean_latency_s: Nonnegative | None
    C_norm: Score | None
    L_norm: Score | None
    E: Score | None
    A: Score | None
    R: Score | None
    clear_score: Score | None
    normalization_cohort_sha256: SHA256 | None

    @model_validator(mode="after")
    def validate_metrics(self) -> Self:
        key = self.evidence.comparison
        if set(self.dimensions) != set(DIMENSION_NAMES):
            raise ValueError("dimensions must contain every canonical score dimension")
        if set(self.hard_fail_vectors) != set(self.evidence.run_ids) or any(
            set(vector) != set(key.corpus.task_ids) for vector in self.hard_fail_vectors.values()
        ):
            raise ValueError("hard-fail vectors must cover exact runs and tasks")
        if self.R is not None and key.reliability_k > key.n_runs:
            raise ValueError("unmeasured pass^k must be null")
        if self.engagement_rate == 0 and (self.A is not None or self.governance_eng is not None):
            raise ValueError("zero-tool Assurance and engaged governance must be null")
        if self.mean_cost_usd is None and self.C_norm is not None:
            raise ValueError("unmeasured cost cannot be normalized")
        if self.mean_latency_s is None and self.L_norm is not None:
            raise ValueError("unmeasured latency cannot be normalized")
        efficacy = self.cup if self.cup is not None else self.E
        if self.clear_score is not None and None in (
            self.C_norm,
            self.L_norm,
            efficacy,
            self.A,
            self.R,
        ):
            raise ValueError("CLEAR requires all five measurable axes")
        if (self.C_norm is not None or self.L_norm is not None) and (
            self.normalization_cohort_sha256 is None
        ):
            raise ValueError("normalized scores require the cohort identity")
        return self

    def content_bytes(self) -> bytes:
        return canonical_bytes(self.model_dump(mode="json", exclude={"evidence": {"recorded_at"}}))


def group_comparable(entries: list[HubLeaderboardEntry]) -> dict[str, list[HubLeaderboardEntry]]:
    """Find candidate ranked cohorts; leave unverified or historical rows out."""
    groups: dict[str, list[HubLeaderboardEntry]] = {}
    for entry in entries:
        if entry.evidence.rankable():
            groups.setdefault(entry.evidence.comparison.fingerprint(), []).append(entry)
    return groups


class HubLeaderboardSnapshot(Contract):
    entries: Annotated[list[HubLeaderboardEntry], Field(min_length=1)]
    created_at: AwareDatetime

    @model_validator(mode="after")
    def validate_cohort(self) -> Self:
        groups = group_comparable(self.entries)
        if len(groups) != 1 or len(next(iter(groups.values()))) != len(self.entries):
            raise ValueError("ranking requires one compatible, maintainer-verified cohort")
        fingerprints = _unique_sorted([entry.evidence.fingerprint() for entry in self.entries])
        cohort = digest(fingerprints)
        n_cost = sum(entry.mean_cost_usd is not None for entry in self.entries)
        n_latency = sum(entry.mean_latency_s is not None for entry in self.entries)
        for entry in self.entries:
            if entry.normalization_cohort_sha256 not in (None, cohort):
                raise ValueError("normalized scores belong to a different cohort")
            if (entry.C_norm is not None and n_cost < 2) or (
                entry.L_norm is not None and n_latency < 2
            ):
                raise ValueError("cross-model normalization requires at least two measurements")
        self.entries = sorted(self.entries, key=lambda entry: entry.evidence.fingerprint())
        return self

    def content_bytes(self) -> bytes:
        return canonical_bytes(
            self.model_dump(
                mode="json",
                exclude={"created_at": True, "entries": {"__all__": {"evidence": {"recorded_at"}}}},
            )
        )


class HubTraceReleaseMetadata(Contract):
    release_fingerprint: SHA256
    task: HubTaskRecord
    run_id: Text
    trace_sha256: SHA256
    redaction_review_sha256: SHA256
    consent_review_sha256: SHA256
    recorded_at: AwareDatetime

    def content_bytes(self) -> bytes:
        return canonical_bytes(self.model_dump(mode="json", exclude={"recorded_at"}))
