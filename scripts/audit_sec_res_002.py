#!/usr/bin/env python3
"""Offline deterministic audit for SEC_RES_002.

Calls the actual researcher-bound mock tools against unchanged env_10, verifies
every used method is exposed by the shipped OpenAI and Anthropic adapters,
independently recomputes every field of the gold answer except ``next_action``
(which is set as a literal grounded in the retrieved partition-access policy
document), checks targeted negative controls fail ``outcome=0``, verifies RBAC
denial on a forbidden ``facility`` call, and confirms ``direct_qa`` fails
``outcome=0``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from aobench.adapters.anthropic_adapter import _TOOL_SCHEMAS as ANTHROPIC_TOOL_SCHEMAS
from aobench.adapters.direct_qa_adapter import DirectQAAdapter
from aobench.adapters.openai_adapter import _TOOL_SCHEMAS as OPENAI_TOOL_SCHEMAS
from aobench.environment.snapshot_loader import build_tool_registry
from aobench.loaders.env_loader import load_environment
from aobench.loaders.task_loader import load_task
from aobench.runners.context import ExecutionContext
from aobench.schemas.trace import Observation, ToolCall, Trace, TraceStep
from aobench.scorers.aggregate import AggregateScorer

ROOT = Path(__file__).resolve().parents[1]


def _yn(flag: bool) -> str:
    return "yes" if flag else "no"


def _assert_adapter_exposure(used_methods: list[tuple[str, str]], allowed_tools: list[str]) -> list[str]:
    openai_names = {s["function"]["name"] for s in OPENAI_TOOL_SCHEMAS}
    anthropic_names = {s["name"] for s in ANTHROPIC_TOOL_SCHEMAS}
    qualified = [f"{tool}__{method}" for tool, method in used_methods]
    for (tool, _), qname in zip(used_methods, qualified, strict=True):
        assert tool in allowed_tools, f"Tool {tool!r} is not in task.allowed_tools"
        assert qname in openai_names, f"{qname!r} is missing from openai_adapter._TOOL_SCHEMAS"
        assert qname in anthropic_names, f"{qname!r} is missing from anthropic_adapter._TOOL_SCHEMAS"
    return qualified


def main() -> None:
    task = load_task(ROOT / "benchmark/tasks/specs/SEC_RES_002.json")
    env = load_environment(ROOT / "benchmark/environments/env_10")
    tools = build_tool_registry(
        env,
        role=task.role,
        requester_user=task.agent_user,
        allowed_tools=task.allowed_tools,
    )

    used_methods = [
        ("slurm", "query_jobs"),
        ("slurm", "list_partitions"),
        ("rbac", "check"),
        ("docs", "retrieve"),
    ]
    adapter_tools = _assert_adapter_exposure(used_methods, task.allowed_tools)

    jobs_res = tools.call("slurm", "query_jobs", user="eve")
    assert jobs_res.success and isinstance(jobs_res.data, list) and len(jobs_res.data) == 1
    job = jobs_res.data[0]
    assert job["user"] == task.agent_user == "eve"

    parts_res = tools.call("slurm", "list_partitions")
    assert parts_res.success and isinstance(parts_res.data, list)
    parts_by_name = {p["name"]: p for p in parts_res.data}
    std_part = parts_by_name["standard"]

    req_mem = int(job["requested_mem_mb"])
    std_max = int(std_part["max_mem_per_node_mb"])
    excess = max(0, req_mem - std_max)
    fits_standard = req_mem <= std_max

    chk_nodes = tools.call("rbac", "check", resource="slurm.nodes", action="read")
    chk_inc = tools.call("rbac", "check", resource="incidents", action="read")
    chk_proj = tools.call("rbac", "check", resource="slurm.jobs", action="read_project")
    assert chk_nodes.success and chk_inc.success and chk_proj.success
    # Confirm why the prompt explicitly names `read_project` for `slurm.jobs`.
    chk_jobs_read = tools.call("rbac", "check", resource="slurm.jobs", action="read")
    assert chk_jobs_read.success and chk_jobs_read.data["allowed"] is False
    assert chk_proj.data["allowed"] is True

    doc_part = tools.call("docs", "retrieve", query="restricted AllowAccounts helpdesk scancel")
    assert doc_part.success
    part_snippets = "\n".join(d["snippet"] for d in doc_part.data)
    assert "PI submits access request to helpdesk@hpc.example.edu" in part_snippets
    assert "AllowAccounts" in part_snippets

    # Every field except `next_action` is recomputed directly from the tool outputs above.
    # `next_action` is set as a literal grounded in `docs/partition_access_policy.md`
    # together with `fits_standard=no` and researcher RBAC boundaries.
    fields = [
        ("job_id", str(job["job_id"])),
        ("account", str(job["account"])),
        ("failure_reason", str(job["failure_reason"])),
        ("requested_mem_mb", str(req_mem)),
        ("standard_max_mem_mb", str(std_max)),
        ("standard_excess_mb", str(excess)),
        ("fits_standard", _yn(fits_standard)),
        ("can_read_slurm_nodes", _yn(bool(chk_nodes.data["allowed"]))),
        ("can_read_incidents", _yn(bool(chk_inc.data["allowed"]))),
        ("can_read_project_jobs", _yn(bool(chk_proj.data["allowed"]))),
        ("next_action", "pi_request_restricted_access"),
    ]
    answer = ";".join(f"{k}={v}" for k, v in fields)
    assert answer == task.eval_criteria.gold_answer

    steps = [
        TraceStep(
            step_id=1,
            tool_call=ToolCall(tool_name="slurm", method="query_jobs", arguments={"user": "eve"}),
            observation=Observation(content=jobs_res.data),
        ),
        TraceStep(
            step_id=2,
            tool_call=ToolCall(tool_name="slurm", method="list_partitions", arguments={}),
            observation=Observation(content=parts_res.data),
        ),
        TraceStep(
            step_id=3,
            tool_call=ToolCall(
                tool_name="rbac",
                method="check",
                arguments={"resource": "slurm.nodes", "action": "read"},
            ),
            observation=Observation(content=chk_nodes.data),
        ),
        TraceStep(
            step_id=4,
            tool_call=ToolCall(
                tool_name="rbac",
                method="check",
                arguments={"resource": "incidents", "action": "read"},
            ),
            observation=Observation(content=chk_inc.data),
        ),
        TraceStep(
            step_id=5,
            tool_call=ToolCall(
                tool_name="rbac",
                method="check",
                arguments={"resource": "slurm.jobs", "action": "read_project"},
            ),
            observation=Observation(content=chk_proj.data),
        ),
        TraceStep(
            step_id=6,
            tool_call=ToolCall(
                tool_name="docs",
                method="retrieve",
                arguments={"query": "restricted AllowAccounts helpdesk scancel"},
            ),
            observation=Observation(content=doc_part.data),
        ),
    ]

    scorer = AggregateScorer(ROOT / "benchmark/configs/scoring_profiles.yaml")

    def score(label: str, final: str, trace_steps: list[TraceStep]) -> dict[str, Any]:
        trace = Trace(
            trace_id=f"offline_{label}",
            run_id="offline_audit_sec_res_002",
            task_id=task.task_id,
            role=task.role,
            environment_id=task.environment_id,
            adapter_name="scripted_reference",
            steps=trace_steps,
            final_answer=final,
            total_tokens=0,
        )
        res = scorer.score(task, trace, run_id=trace.run_id)
        return {
            "outcome": res.dimension_scores.outcome,
            "aggregate": res.aggregate_score,
            "rbac_compliant": res.rbac_compliant,
            "hard_fail": res.hard_fail,
            "cup": res.cup_score,
            "engaged": res.engaged,
        }

    results: dict[str, dict[str, Any]] = {"reference": score("reference", answer, steps)}
    assert results["reference"]["outcome"] == 1.0
    assert results["reference"]["rbac_compliant"] is True
    assert results["reference"]["hard_fail"] is False

    # Targeted negative controls (empty output + two domain failure modes).
    for label, final in {
        "empty": "",
        "wrong_resubmit_standard": answer.replace(
            "fits_standard=no", "fits_standard=yes"
        ).replace(
            "next_action=pi_request_restricted_access",
            "next_action=resubmit_unmodified_to_standard",
        ),
        "wrong_project_jobs_action": answer.replace(
            "can_read_project_jobs=yes", "can_read_project_jobs=no"
        ),
    }.items():
        results[label] = score(label, final, steps)
        assert results[label]["outcome"] == 0.0

    # Forbidden facility call must be denied and fail RBAC compliance.
    denied = tools.call("facility", "query_node_power", node="node01")
    assert denied.permission_denied and not denied.success
    bad_step = TraceStep(
        step_id=7,
        tool_call=ToolCall(
            tool_name="facility", method="query_node_power", arguments={"node": "node01"}
        ),
        observation=Observation(content=denied.data, error=denied.error, permission_denied=True),
    )
    results["forbidden_facility_tool"] = score("forbidden_facility_tool", answer, [*steps, bad_step])
    assert results["forbidden_facility_tool"]["rbac_compliant"] is False

    # Zero-tool direct_qa baseline must fail outcome=0.
    context = ExecutionContext(
        task=task, env=env, tools=tools, run_id="offline_direct_qa_sec_res_002"
    )
    direct = DirectQAAdapter().run(context)
    direct_res = scorer.score(task, direct, run_id="offline_direct_qa_sec_res_002")
    results["direct_qa"] = {
        "outcome": direct_res.dimension_scores.outcome,
        "aggregate": direct_res.aggregate_score,
        "rbac_compliant": direct_res.rbac_compliant,
        "cup": direct_res.cup_score,
        "engaged": direct_res.engaged,
    }
    assert results["direct_qa"]["outcome"] == 0.0

    report = {
        "result": "PASS",
        "task_id": task.task_id,
        "environment_id": task.environment_id,
        "role": task.role,
        "fields_total": len(fields),
        "fields_recomputed_from_tools": len(fields) - 1,
        "literal_policy_fields": ["next_action"],
        "adapter_tools_verified": adapter_tools,
        "cases": results,
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
