"""Unit tests for the reusable deterministic evidence-audit helper."""

from __future__ import annotations

import pytest

from aobench.schemas.trace import Observation, ToolCall, TraceStep
from scripts.audit_sec_des_002 import build_sec_des_002_audit
from scripts.audit_task_evidence import (
    adapter_tool_exposure,
    assert_trace_tools_allowed_and_exposed,
    run_evidence_audit,
)


def test_sec_des_002_evidence_audit_passes() -> None:
    report = run_evidence_audit(build_sec_des_002_audit())
    assert report["result"] == "PASS"
    assert report["task_id"] == "SEC_DES_002"
    assert report["environment_id"] == "env_15"
    assert report["role"] == "system_designer"
    assert report["fields_total"] == 9
    assert report["fields_recomputed_from_tools"] == 8
    assert report["literal_policy_fields"] == ["next_action"]
    assert report["adapters_verified"] == ["openai", "anthropic", "gemini"]
    assert report["adapter_tools_verified"] == [
        "slurm__query_jobs",
        "slurm__list_partitions",
        "rbac__check",
        "docs__retrieve",
    ]
    assert report["cases"]["reference"]["outcome"] == 1.0
    assert report["cases"]["reference"]["rbac_compliant"] is True
    assert report["cases"]["reference"]["cup"] == 1.0
    assert report["cases"]["empty"]["outcome"] == 0.0
    assert report["cases"]["wrong_direct_scancel"]["outcome"] == 0.0
    assert report["cases"]["wrong_used_instead_of_requested"]["outcome"] == 0.0
    assert report["cases"]["forbidden_facility_tool"]["rbac_compliant"] is False
    assert report["cases"]["forbidden_facility_tool"]["cup"] == 0.0
    assert report["cases"]["direct_qa"]["outcome"] == 0.0


def test_adapter_tool_exposure_covers_all_three_llm_adapters() -> None:
    exposed = adapter_tool_exposure(["slurm", "rbac", "docs"])
    assert set(exposed) == {"openai", "anthropic", "gemini"}
    for adapter_name, tools in exposed.items():
        assert "slurm__query_jobs" in tools, adapter_name
        assert "slurm__list_partitions" in tools, adapter_name
        assert "rbac__check" in tools, adapter_name
        assert "docs__retrieve" in tools, adapter_name
        assert "facility__query_node_power" not in tools, adapter_name


def test_assert_trace_tools_rejects_unexposed_method() -> None:
    spec = build_sec_des_002_audit()
    unexposed_step = TraceStep(
        step_id=99,
        tool_call=ToolCall(tool_name="rbac", method="list_permissions", arguments={}),
        observation=Observation(content=[]),
    )
    with pytest.raises(AssertionError, match="missing from .* adapter tool schemas"):
        assert_trace_tools_allowed_and_exposed(spec.task, spec.tools, [unexposed_step])


def test_assert_trace_tools_rejects_disallowed_tool() -> None:
    spec = build_sec_des_002_audit()
    forbidden_step = TraceStep(
        step_id=99,
        tool_call=ToolCall(
            tool_name="facility", method="query_node_power", arguments={"node": "node01"}
        ),
        observation=Observation(content=[]),
    )
    with pytest.raises(AssertionError, match="not in task.allowed_tools"):
        assert_trace_tools_allowed_and_exposed(spec.task, spec.tools, [forbidden_step])
