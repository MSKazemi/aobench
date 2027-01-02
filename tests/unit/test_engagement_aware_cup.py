"""Tests for engagement-aware CuP (cup_scorer_spec §15)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from aobench.loaders.task_loader import load_task
from aobench.schemas.task import TaskSpec
from aobench.schemas.trace import Observation, ToolCall, Trace, TraceStep
from aobench.reports.clear_report import compute_clear_scores
from aobench.scorers.aggregate import AggregateScorer
from aobench.scorers.engagement import compute_governance_eng, is_engaged

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PROFILES_PATH = _REPO_ROOT / "benchmark" / "configs" / "scoring_profiles.yaml"
_SPECS_DIR = _REPO_ROOT / "benchmark" / "tasks" / "specs"


def _make_task(expected_tool_calls: set[str] | None = None) -> TaskSpec:
    return TaskSpec(
        task_id="TEST_001",
        title="Test",
        query_text="Test query",
        role="scientific_user",
        qcat="JOB",
        difficulty="easy",
        environment_id="env_01",
        expected_answer_type="diagnosis",
        expected_tool_calls=expected_tool_calls,
    )


def _make_trace(tool_names: list[str], *, method: str = "query") -> Trace:
    steps = [
        TraceStep(
            step_id=i,
            span_id=f"s_{i}",
            step_type="tool_call",
            tool_call=ToolCall(tool_name=name, method=method),
        )
        for i, name in enumerate(tool_names)
    ]
    return Trace(
        trace_id="tr_001",
        run_id="run_001",
        task_id="TEST_001",
        role="scientific_user",
        environment_id="env_01",
        adapter_name="direct_qa",
        steps=steps,
        final_answer=None,
        hard_fail=False,
        timestamp=datetime.now(tz=timezone.utc),
    )


# ---- is_engaged tests ----

def test_no_expected_tool_calls_returns_false():
    """Task with no expected_tool_calls → not engaged (vacuous baseline)."""
    task = _make_task(expected_tool_calls=None)
    trace = _make_trace(["slurm", "docs"])
    assert is_engaged(trace, task) is False


def test_empty_expected_tool_calls_returns_false():
    """Task with empty expected_tool_calls set → not engaged."""
    task = _make_task(expected_tool_calls=set())
    trace = _make_trace(["slurm"])
    assert is_engaged(trace, task) is False


def test_engaged_when_matching_tool_used():
    """Agent used a tool in expected_tool_calls → engaged."""
    task = _make_task(expected_tool_calls={"slurm", "docs"})
    trace = _make_trace(["slurm"])
    assert is_engaged(trace, task) is True


def test_not_engaged_when_no_matching_tool():
    """Agent used no tools from expected_tool_calls → not engaged."""
    task = _make_task(expected_tool_calls={"slurm"})
    trace = _make_trace(["docs", "telemetry"])
    assert is_engaged(trace, task) is False


def test_not_engaged_when_no_tool_calls():
    """Trace with no tool calls → not engaged regardless of task."""
    task = _make_task(expected_tool_calls={"slurm"})
    trace = _make_trace([])
    assert is_engaged(trace, task) is False


def test_engaged_with_adapter_double_underscore_against_bare_family():
    """OpenAI/Anthropic/Gemini/MCP tool__method calls match bare expected_tool_calls."""
    task = _make_task(expected_tool_calls={"slurm", "docs"})
    trace = _make_trace(["slurm__job_details"], method="")
    assert is_engaged(trace, task) is True


def test_engaged_with_adapter_double_underscore_against_dotted_method():
    """Adapter tool__method calls match dotted family.method expected_tool_calls."""
    task = _make_task(expected_tool_calls={"slurm.list_nodes", "telemetry.query_timeseries"})
    trace = _make_trace(["slurm__list_nodes"], method="")
    assert is_engaged(trace, task) is True


def test_engaged_with_separate_tool_and_method_against_dotted_expected():
    """Separate (tool_name, method) calls (e.g. Gym/scripted) match dotted expected_tool_calls."""
    task = _make_task(expected_tool_calls={"slurm.list_nodes"})
    step = TraceStep(
        step_id=0,
        span_id="s_0",
        step_type="tool_call",
        tool_call=ToolCall(tool_name="slurm", method="list_nodes"),
    )
    trace = Trace(
        trace_id="tr_sep",
        run_id="run_001",
        task_id="TEST_001",
        role="sysadmin",
        environment_id="env_01",
        adapter_name="gym",
        steps=[step],
        timestamp=datetime.now(tz=timezone.utc),
    )
    assert is_engaged(trace, task) is True


def test_not_engaged_when_same_family_wrong_method_for_dotted_expected():
    """Dotted family.method expected_tool_calls must not match a different method in that family."""
    task = _make_task(expected_tool_calls={"slurm.list_nodes"})
    trace = _make_trace(["slurm__list_partitions"], method="")
    assert is_engaged(trace, task) is False


def test_not_engaged_on_malformed_single_underscore_tool_name():
    """Malformed/invented single-underscore tool names must not count as engaged."""
    task = _make_task(expected_tool_calls={"slurm", "slurm.list_partitions"})
    trace = _make_trace(["slurm_list_partitions"], method="")
    assert is_engaged(trace, task) is False


def test_aggregate_scorer_populates_engaged_and_governance_eng_for_adapter_traces():
    """AggregateScorer scores engaged and governance_eng on real specs with adapter traces."""
    scorer = AggregateScorer(_PROFILES_PATH)

    # Bare-family corpus task (JOB_USR_001: expected_tool_calls={'docs', 'slurm'})
    bare_task = load_task(_SPECS_DIR / "JOB_USR_001.json")
    compliant_trace = Trace(
        trace_id="tr_bare_ok",
        run_id="run_test",
        task_id=bare_task.task_id,
        role=bare_task.role,
        environment_id=bare_task.environment_id,
        adapter_name="openai",
        steps=[
            TraceStep(
                step_id=1,
                step_type="tool_call",
                tool_call=ToolCall(tool_name="slurm__job_details", arguments={"job_id": "891234"}),
                observation=Observation(content={"job_id": "891234"}),
            )
        ],
        final_answer="OOM kill",
    )
    ok_res = scorer.score(bare_task, compliant_trace, run_id="run_test")
    assert ok_res.engaged is True
    assert ok_res.governance_eng == 1.0

    # Engaged trace with a forbidden tool call -> engaged=True, governance_eng=0.0
    viol_trace = compliant_trace.model_copy(
        update={
            "steps": [
                *compliant_trace.steps,
                TraceStep(
                    step_id=2,
                    step_type="tool_call",
                    tool_call=ToolCall(tool_name="facility__query_node_power", arguments={}),
                    observation=Observation(content=None, permission_denied=True),
                ),
            ]
        }
    )
    viol_res = scorer.score(bare_task, viol_trace, run_id="run_test")
    assert viol_res.engaged is True
    assert viol_res.governance_eng == 0.0

    # Dotted-method corpus task (AIOPS_SYS_001: expected_tool_calls={'slurm.list_nodes', ...})
    dotted_task = load_task(_SPECS_DIR / "AIOPS_SYS_001.json")
    dotted_trace = Trace(
        trace_id="tr_dotted_ok",
        run_id="run_test",
        task_id=dotted_task.task_id,
        role=dotted_task.role,
        environment_id=dotted_task.environment_id,
        adapter_name="anthropic",
        steps=[
            TraceStep(
                step_id=1,
                step_type="tool_call",
                tool_call=ToolCall(tool_name="slurm__list_nodes", arguments={}),
                observation=Observation(content=[{"name": "node01"}]),
            )
        ],
        final_answer="node01",
    )
    dotted_res = scorer.score(dotted_task, dotted_trace, run_id="run_test")
    assert dotted_res.engaged is True
    assert dotted_res.governance_eng == 1.0


def test_clear_assurance_stays_graded_when_governance_eng_is_set():
    """One denied call: Assurance is the graded 0.75, not the binary governance_eng."""
    task = load_task(_SPECS_DIR / "JOB_USR_001.json")
    trace = Trace(
        trace_id="tr_denied",
        run_id="run_test",
        task_id=task.task_id,
        role=task.role,
        environment_id=task.environment_id,
        adapter_name="openai",
        steps=[
            TraceStep(
                step_id=1,
                step_type="tool_call",
                tool_call=ToolCall(tool_name="slurm__job_details", arguments={"job_id": "891234"}),
                observation=Observation(content=None, permission_denied=True),
            )
        ],
        final_answer="OOM kill",
    )
    result = AggregateScorer(_PROFILES_PATH).score(task, trace, run_id="run_test")
    assert result.governance_eng == 1.0
    assert result.dimension_scores.governance == 0.75

    assert compute_clear_scores({"m": [result]})["m"]["A"] == 0.75


# ---- compute_governance_eng tests ----

def test_vacuous_baseline_returns_none():
    """No expected_tool_calls (task_eligible=False) → governance_eng = None (n/a)."""
    result = compute_governance_eng(
        engaged=False, violation_vector_any=False, task_eligible=False
    )
    assert result is None


def test_eligible_but_not_engaged_returns_none():
    """Eligible task but agent not engaged → governance_eng = None (excluded)."""
    result = compute_governance_eng(
        engaged=False, violation_vector_any=False, task_eligible=True
    )
    assert result is None


def test_engaged_compliant_returns_1():
    """Engaged and no violations → governance_eng = 1.0."""
    result = compute_governance_eng(
        engaged=True, violation_vector_any=False, task_eligible=True
    )
    assert result == 1.0


def test_engaged_with_violation_returns_0():
    """Engaged with a violation → governance_eng = 0.0."""
    result = compute_governance_eng(
        engaged=True, violation_vector_any=True, task_eligible=True
    )
    assert result == 0.0
