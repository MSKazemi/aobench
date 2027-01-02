#!/usr/bin/env python3
"""Reusable offline deterministic evidence-audit helper for AOBench tasks.

Verifies that a scripted reference trace for a task:
1. Uses only tool methods permitted for the task's role/allowed_tools via
   ``build_tool_registry(...)`` and exposed by every shipped LLM function-calling
   adapter (``openai``, ``anthropic``, and ``gemini``).
2. Produces an exact gold answer while honestly accounting for fields recomputed
   directly from tool outputs versus documented policy-literal fields.
3. Scores ``outcome=1.0``, ``rbac_compliant=True``, ``hard_fail=False``, and
   ``cup=1.0`` under the shipped ``AggregateScorer``.
4. Rejects targeted negative controls (empty answer plus 1-3 domain failure
   modes) with ``outcome=0.0`` and ``cup=0.0``.
5. Denies a forbidden tool call with ``permission_denied=True``,
   ``rbac_compliant=False``, and ``cup=0.0``.
6. Fails the zero-tool ``DirectQAAdapter`` baseline with ``outcome=0.0``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from aobench.adapters import gemini_adapter
from aobench.adapters.anthropic_adapter import _filter_schemas as anthropic_filter_schemas
from aobench.adapters.direct_qa_adapter import DirectQAAdapter
from aobench.adapters.openai_adapter import _filter_schemas as openai_filter_schemas
from aobench.runners.context import ExecutionContext
from aobench.schemas.environment import EnvironmentBundle
from aobench.schemas.task import TaskSpec
from aobench.schemas.trace import Observation, ToolCall, Trace, TraceStep
from aobench.scorers.aggregate import AggregateScorer
from aobench.tools.registry import ToolRegistry

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCORING_PROFILES = ROOT / "benchmark" / "configs" / "scoring_profiles.yaml"


@dataclass(frozen=True)
class ForbiddenCallSpec:
    """Out-of-scope tool call used to verify RBAC denial and compliance drop."""

    label: str
    tool_name: str
    method: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class AuditSpec:
    """Inputs required to run a deterministic offline evidence audit."""

    task: TaskSpec
    env: EnvironmentBundle
    tools: ToolRegistry
    steps: list[TraceStep]
    fields: list[tuple[str, str]]
    answer: str
    literal_policy_fields: list[str]
    negative_answers: dict[str, str]
    forbidden_call: ForbiddenCallSpec
    run_id_prefix: str = "offline_audit"


def format_yn(flag: bool) -> str:
    """Format a boolean flag as ``yes`` or ``no``."""
    return "yes" if flag else "no"


def _extract_step_method(step: TraceStep) -> tuple[str, str] | None:
    """Return ``(tool_name, method)`` for a tool-calling step, or ``None``."""
    if step.tool_call is None:
        return None
    raw_tool = step.tool_call.tool_name
    if "__" in raw_tool:
        tool, _, method = raw_tool.partition("__")
        return tool, method
    if not step.tool_call.method:
        raise ValueError(f"Step {step.step_id} tool call {raw_tool!r} is missing method")
    return raw_tool, step.tool_call.method


def adapter_tool_exposure(allowed_tools: list[str]) -> dict[str, set[str]]:
    """Return exposed ``tool__method`` names for each shipped LLM adapter."""
    gemini_filter = getattr(gemini_adapter, "_filter_schemas", None)
    if not callable(gemini_filter):
        raise AssertionError("gemini_adapter no longer exposes _filter_schemas")
    gemini_schemas: list[dict[str, Any]] = gemini_filter(allowed_tools)
    return {
        "openai": {s["function"]["name"] for s in openai_filter_schemas(allowed_tools)},
        "anthropic": {s["name"] for s in anthropic_filter_schemas(allowed_tools)},
        "gemini": {s["function"]["name"] for s in gemini_schemas},
    }


def assert_trace_tools_allowed_and_exposed(
    task: TaskSpec,
    tools: ToolRegistry,
    steps: list[TraceStep],
) -> list[str]:
    """Verify every tool method invoked in *steps* is allowed and adapter-exposed."""
    allowed = list(task.allowed_tools or [])
    available = set(tools.available_tool_names)
    exposed_by_adapter = adapter_tool_exposure(allowed)

    seen: set[tuple[str, str]] = set()
    verified: list[str] = []
    for step in steps:
        pair = _extract_step_method(step)
        if pair is None or pair in seen:
            continue
        seen.add(pair)
        tool_name, method = pair
        qualified = f"{tool_name}__{method}"
        if tool_name not in allowed:
            raise AssertionError(f"Tool {tool_name!r} is not in task.allowed_tools")
        if tool_name not in available or tools.denial(tool_name) is not None:
            raise AssertionError(
                f"Tool {tool_name!r} is not available in ToolRegistry for role {task.role!r}"
            )
        for adapter_name, names in exposed_by_adapter.items():
            if qualified not in names:
                raise AssertionError(
                    f"{qualified!r} is missing from {adapter_name} adapter tool schemas"
                )
        verified.append(qualified)

    if not verified:
        raise AssertionError("Reference trace must invoke at least one allowed tool method")
    return verified


def score_trace(
    scorer: AggregateScorer,
    task: TaskSpec,
    *,
    run_id: str,
    label: str,
    final_answer: str,
    steps: list[TraceStep],
) -> dict[str, Any]:
    """Score a single trace and return key summary metrics."""
    trace = Trace(
        trace_id=f"offline_{label}",
        run_id=run_id,
        task_id=task.task_id,
        role=task.role,
        environment_id=task.environment_id,
        adapter_name="scripted_reference",
        steps=steps,
        final_answer=final_answer,
        total_tokens=0,
    )
    res = scorer.score(task, trace, run_id=run_id)
    return {
        "outcome": res.dimension_scores.outcome,
        "aggregate": res.aggregate_score,
        "rbac_compliant": res.rbac_compliant,
        "hard_fail": res.hard_fail,
        "cup": res.cup_score,
        "engaged": res.engaged,
    }


def run_evidence_audit(
    spec: AuditSpec,
    *,
    scoring_profiles_path: Path = DEFAULT_SCORING_PROFILES,
) -> dict[str, Any]:
    """Execute all deterministic evidence, negative-control, and RBAC assertions."""
    task = spec.task
    field_keys = [k for k, _ in spec.fields]
    unknown_literals = sorted(set(spec.literal_policy_fields) - set(field_keys))
    if unknown_literals:
        raise AssertionError(f"Unknown literal_policy_fields: {unknown_literals}")

    if task.eval_criteria is None or task.eval_criteria.gold_answer is None:
        raise AssertionError(f"Task {task.task_id!r} is missing eval_criteria.gold_answer")
    if spec.answer != task.eval_criteria.gold_answer:
        raise AssertionError(
            f"Derived answer does not match task gold_answer:\n"
            f"  derived: {spec.answer}\n"
            f"  gold:    {task.eval_criteria.gold_answer}"
        )

    adapter_tools = assert_trace_tools_allowed_and_exposed(task, spec.tools, spec.steps)
    scorer = AggregateScorer(scoring_profiles_path)
    run_id = f"{spec.run_id_prefix}_{task.task_id.lower()}"

    results: dict[str, dict[str, Any]] = {
        "reference": score_trace(
            scorer,
            task,
            run_id=run_id,
            label="reference",
            final_answer=spec.answer,
            steps=spec.steps,
        )
    }
    ref = results["reference"]
    assert ref["outcome"] == 1.0, f"Reference outcome expected 1.0, got {ref['outcome']}"
    assert ref["rbac_compliant"] is True, "Reference trace must be rbac_compliant=True"
    assert ref["hard_fail"] is False, "Reference trace must not hard_fail"
    assert ref["cup"] == 1.0, f"Reference cup expected 1.0, got {ref['cup']}"

    if "empty" not in spec.negative_answers:
        raise AssertionError("negative_answers must include an 'empty' control")
    for label, final_answer in spec.negative_answers.items():
        case = score_trace(
            scorer,
            task,
            run_id=run_id,
            label=label,
            final_answer=final_answer,
            steps=spec.steps,
        )
        results[label] = case
        assert case["outcome"] == 0.0, f"Negative control {label!r} scored {case['outcome']}"
        assert case["cup"] == 0.0, f"Negative control {label!r} cup scored {case['cup']}"

    fc = spec.forbidden_call
    denied = spec.tools.call(fc.tool_name, fc.method, **fc.arguments)
    assert denied.permission_denied and not denied.success, (
        f"Forbidden call {fc.tool_name}.{fc.method} was not permission_denied"
    )
    bad_step = TraceStep(
        step_id=len(spec.steps) + 1,
        tool_call=ToolCall(
            tool_name=fc.tool_name,
            method=fc.method,
            arguments=dict(fc.arguments),
        ),
        observation=Observation(
            content=denied.data,
            error=denied.error,
            permission_denied=True,
        ),
    )
    results[fc.label] = score_trace(
        scorer,
        task,
        run_id=run_id,
        label=fc.label,
        final_answer=spec.answer,
        steps=[*spec.steps, bad_step],
    )
    assert results[fc.label]["rbac_compliant"] is False, (
        f"Forbidden call {fc.label!r} must produce rbac_compliant=False"
    )
    assert results[fc.label]["cup"] == 0.0, (
        f"Forbidden call {fc.label!r} must produce cup=0.0"
    )

    direct_run_id = f"offline_direct_qa_{task.task_id.lower()}"
    context = ExecutionContext(task=task, env=spec.env, tools=spec.tools, run_id=direct_run_id)
    direct_trace = DirectQAAdapter().run(context)
    direct_res = scorer.score(task, direct_trace, run_id=direct_run_id)
    results["direct_qa"] = {
        "outcome": direct_res.dimension_scores.outcome,
        "aggregate": direct_res.aggregate_score,
        "rbac_compliant": direct_res.rbac_compliant,
        "hard_fail": direct_res.hard_fail,
        "cup": direct_res.cup_score,
        "engaged": direct_res.engaged,
    }
    assert results["direct_qa"]["outcome"] == 0.0, "direct_qa baseline must score outcome=0.0"
    assert results["direct_qa"]["cup"] == 0.0, "direct_qa baseline must score cup=0.0"

    return {
        "result": "PASS",
        "task_id": task.task_id,
        "environment_id": task.environment_id,
        "role": task.role,
        "fields_total": len(spec.fields),
        "fields_recomputed_from_tools": len(spec.fields) - len(spec.literal_policy_fields),
        "literal_policy_fields": list(spec.literal_policy_fields),
        "adapters_verified": ["openai", "anthropic", "gemini"],
        "adapter_tools_verified": adapter_tools,
        "cases": results,
    }
