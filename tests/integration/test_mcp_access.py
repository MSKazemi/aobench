"""Exercise the role check through each MCP binding with local identity fixtures."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from aobench.server.mcp import create_server
from aobench.server.mcp.access import EvaluationAccess
from aobench.service import BenchmarkService, RoleForbidden

fastmcp = pytest.importorskip("fastmcp")


@pytest.fixture()
def institution(monkeypatch, tmp_path):
    monkeypatch.setenv("AOBENCH_MCP_ISSUER", "https://issuer.example")
    monkeypatch.setenv("AOBENCH_MCP_JWKS_URI", "https://issuer.example/keys")
    monkeypatch.setenv("AOBENCH_MCP_GROUP_CLAIM", "campus_groups")
    monkeypatch.setenv(
        "AOBENCH_MCP_GROUP_ROLES",
        '{"lab":["scientific_user","researcher"],"ops":["sysadmin"]}',
    )
    claims = {"campus_groups": ["lab"], "role": "sysadmin"}
    monkeypatch.setattr(
        "fastmcp.server.dependencies.get_access_token", lambda: SimpleNamespace(claims=claims)
    )
    return BenchmarkService(output_root=tmp_path), claims


@pytest.mark.parametrize("membership", [None, [], ["other"], ["lab", 1], {"lab": True}])
def test_unmapped_or_malformed_membership_denied(institution, membership):
    svc, claims = institution
    claims["campus_groups"] = membership
    with pytest.raises(RoleForbidden):
        EvaluationAccess.from_env(svc).require("JOB_USR_001")


def test_union_and_all_results_required(institution, monkeypatch):
    svc, claims = institution
    access = EvaluationAccess.from_env(svc)
    results = [SimpleNamespace(task_id=tid) for tid in ("JOB_USR_001", "JOB_SYS_003")]
    monkeypatch.setattr(svc, "get_run", lambda _: SimpleNamespace(results=results))
    claims["campus_groups"] = "lab"
    access.require("JOB_USR_001")
    with pytest.raises(RoleForbidden):
        access.require_run("batch")
    claims["campus_groups"] = ["lab", "ops"]
    assert access.require_run("batch") == {"JOB_USR_001", "JOB_SYS_003"}
    results.clear()
    with pytest.raises(RoleForbidden):
        access.require_run("empty")


def test_no_mapping_denies_even_a_known_group(institution, monkeypatch):
    svc, _ = institution
    monkeypatch.delenv("AOBENCH_MCP_GROUP_ROLES")
    with pytest.raises(RoleForbidden):
        EvaluationAccess.from_env(svc).require("JOB_USR_001")


def test_one_group_can_evaluate_multiple_roles(institution):
    svc, _ = institution
    researcher = next(t for t in svc.list_tasks() if t.role == "researcher")
    access = EvaluationAccess.from_env(svc)
    access.require("JOB_USR_001")
    access.require(researcher.task_id)


def test_invalid_role_fails_at_startup(institution, monkeypatch):
    monkeypatch.setenv("AOBENCH_MCP_GROUP_ROLES", '{"ops":["unknown"]}')
    with pytest.raises(RuntimeError, match="GROUP_ROLES"):
        create_server(institution[0])


def test_all_evaluation_paths_check_the_spec_before_work(institution, monkeypatch):
    from fastmcp.exceptions import ToolError
    from mcp.shared.exceptions import McpError

    svc, claims = institution
    server = create_server(svc)
    user = {"task_id": "JOB_USR_001", "env_id": "env_01"}
    admin = dict(user, task_id="JOB_SYS_003")

    async def exercise():
        async with fastmcp.Client(server) as client:
            await client.read_resource("aobench://catalog/tasks/JOB_SYS_003")
            run = await client.call_tool("run_task", dict(user, role="sysadmin"))
            uri = "aobench://runs/" + run.data["run_id"]
            await client.read_resource(uri + "/report")
            trace = json.loads((await client.read_resource(uri + "/trace"))[0].text)
            assert trace["role"] == "scientific_user"
            await client.call_tool("score_trace", {"task_id": user["task_id"], "trace": trace})
            await client.call_tool("robustness", dict(user, n=2))

            calls = {}
            for method in ("submit_run", "robustness", "score_trace", "get_report", "get_trace"):
                calls[method] = Mock()
                monkeypatch.setattr(svc, method, calls[method])
            for tool, args in (
                ("run_task", dict(admin, role="scientific_user")),
                ("robustness", dict(admin, n=5)),
                ("score_trace", {"task_id": admin["task_id"], "trace": trace}),
            ):
                with pytest.raises(ToolError, match="group grant"):
                    await client.call_tool(tool, args)
            claims["campus_groups"] = "ops"
            for resource in ("/report", "/trace"):
                with pytest.raises(McpError, match="group grant"):
                    await client.read_resource(uri + resource)
            for method in calls.values():
                method.assert_not_called()

    asyncio.run(exercise())


@pytest.mark.parametrize("change", [{"task_id": "JOB_SYS_003"}, {"role": "sysadmin"}])
def test_score_requires_trace_to_match_task_and_role(institution, monkeypatch, change):
    from fastmcp.exceptions import ToolError

    svc, claims = institution
    claims["campus_groups"] = ["lab", "ops"]
    task_id = "JOB_USR_001"
    run = svc.submit_run(task_id, "env_01", "direct_qa")
    trace = svc.get_trace(run.run_id).model_dump(mode="json")
    score = Mock(wraps=svc.score_trace)
    monkeypatch.setattr(svc, "score_trace", score)

    async def exercise():
        async with fastmcp.Client(create_server(svc)) as client:
            with pytest.raises(ToolError, match="Trace must match"):
                await client.call_tool("score_trace", {"task_id": task_id, "trace": trace | change})
        score.assert_not_called()

    asyncio.run(exercise())


def test_saved_trace_needs_a_matching_result(institution, monkeypatch):
    from mcp.shared.exceptions import McpError

    svc, _ = institution
    result = SimpleNamespace(task_id="JOB_USR_001")
    monkeypatch.setattr(svc, "get_run", lambda _: SimpleNamespace(results=[result]))
    monkeypatch.setattr(svc, "get_trace", lambda _: SimpleNamespace(task_id="JOB_SYS_003"))

    async def exercise():
        async with fastmcp.Client(create_server(svc)) as client:
            with pytest.raises(McpError, match="no matching authorized result"):
                await client.read_resource("aobench://runs/batch/trace")

    asyncio.run(exercise())
