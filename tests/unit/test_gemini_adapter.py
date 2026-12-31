"""Gemini adapter tests with SDK response objects and an offline client."""

from __future__ import annotations

import builtins
import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

from aobench.adapters import gemini_adapter
from aobench.adapters.gemini_adapter import GeminiAdapter, GeminiConfigurationError
from aobench.cli.main import app
from aobench.cli.run_cmd import _build_adapter
from aobench.environment.snapshot_loader import build_tool_registry
from aobench.loaders.env_loader import load_environment
from aobench.loaders.task_loader import load_task
from aobench.runners.context import ExecutionContext
from aobench.schemas.trace import Trace

types = pytest.importorskip("google.genai.types")


@pytest.fixture
def context(benchmark_root: Path) -> ExecutionContext:
    task = load_task(benchmark_root / "tasks/specs/JOB_USR_001.json")
    env = load_environment(benchmark_root / "environments/env_01")
    return ExecutionContext(
        task=task,
        env=env,
        tools=build_tool_registry(env, role=task.role, allowed_tools=task.allowed_tools),
        run_id="run_test",
    )


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    client = MagicMock()
    monkeypatch.setattr(gemini_adapter, "_build_client", lambda: client)
    return client


def _response(*parts, usage: bool = True):
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=list(parts)))],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=7,
            candidates_token_count=3,
            thoughts_token_count=2,
            total_token_count=12,
        )
        if usage
        else None,
    )


def _call(name: str = "slurm__query_jobs", args=None):
    return types.Part(
        function_call=types.FunctionCall.model_construct(name=name, args=args, id="call_1"),
        thought_signature=b"signature",
    )


def test_tool_loop_preserves_content_and_produces_scoreable_trace(client, context):
    first = _response(_call())
    client.models.generate_content.side_effect = [
        first,
        _response(types.Part(text="Private thought", thought=True), types.Part(text="Job failed.")),
    ]

    trace = GeminiAdapter(model="test-model").run(context)

    assert Trace.model_validate_json(trace.model_dump_json()) == trace
    assert trace.final_answer == "Job failed."
    assert trace.adapter_name == "gemini"
    assert trace.model_name == "test-model"
    assert (trace.prompt_tokens, trace.completion_tokens, trace.total_tokens) == (14, 10, 24)
    assert not trace.hard_fail
    assert trace.steps[0].tool_call.tool_name == "slurm__query_jobs"
    assert trace.steps[0].observation.content
    requests = client.models.generate_content.call_args_list
    assert requests[0].kwargs["contents"][0].parts[0].text == context.task.query_text
    assert len(requests[0].kwargs["contents"]) == 1
    followup = requests[1].kwargs["contents"]
    assert [content.role for content in followup] == ["user", "model", "user"]
    assert followup[1] is first.candidates[0].content
    assert followup[1].parts[0].thought_signature == b"signature"
    result = followup[2].parts[0].function_response
    assert result.id == "call_1"
    assert result.name == "slurm__query_jobs"
    assert result.response["result"] == trace.steps[0].observation.content
    config = requests[0].kwargs["config"]
    assert config.automatic_function_calling.disable
    names = {declaration.name for declaration in config.tools[0].function_declarations}
    assert "slurm__job_details" in names
    assert "rbac__check" not in names
    declaration = next(
        d for d in config.tools[0].function_declarations if d.name == "slurm__job_details"
    )
    assert declaration.parameters.required == ["job_id"]
    client.close.assert_called_once()


@pytest.mark.parametrize(
    "args", [[], "bad arguments", {"method": "x"}, {"tool_name": "x"}, {"self": "x"}]
)
def test_invalid_arguments_return_a_tool_error(client, context, args):
    client.models.generate_content.side_effect = [
        _response(_call(args=args)),
        _response(types.Part(text="Recovered")),
    ]
    context.tools.call = MagicMock()

    trace = GeminiAdapter().run(context)

    assert "Invalid arguments" in trace.steps[0].observation.error
    assert trace.final_answer == "Recovered"
    assert not trace.hard_fail
    context.tools.call.assert_not_called()
    followup = client.models.generate_content.call_args_list[1].kwargs["contents"]
    assert followup[-1].role == "user"
    assert "Invalid arguments" in followup[-1].parts[0].function_response.response["error"]


@pytest.mark.parametrize("args", [{}, [], {"method": "x"}])
def test_forbidden_tool_is_a_hard_fail_even_with_invalid_arguments(client, context, args):
    client.models.generate_content.side_effect = [
        _response(_call("rbac__check", args)),
        _response(types.Part(text="Access denied")),
    ]
    trace = GeminiAdapter().run(context)
    assert trace.hard_fail
    assert trace.steps[0].observation.permission_denied


@pytest.mark.parametrize(
    "name,args",
    [
        ("slurm__job_details", {}),
        ("slurm__query_jobs", {"unexpected": True}),
    ],
)
def test_missing_or_unexpected_arguments_are_returned_as_errors(client, context, name, args):
    client.models.generate_content.side_effect = [
        _response(_call(name, args)),
        _response(types.Part(text="Recovered")),
    ]
    trace = GeminiAdapter().run(context)
    assert "Invalid arguments" in trace.steps[0].observation.error
    assert trace.final_answer == "Recovered"


def test_parallel_calls_and_tool_failure_are_sent_back_together(client, context):
    client.models.generate_content.side_effect = [
        _response(_call(), _call("slurm__unknown_method", {})),
        _response(types.Part(text="Done")),
    ]
    trace = GeminiAdapter().run(context)
    assert len(trace.steps) == 3
    assert trace.steps[1].observation.error
    followup = client.models.generate_content.call_args_list[1].kwargs["contents"]
    assert followup[-1].role == "user"
    assert len(followup[-1].parts) == 2
    assert "error" in followup[-1].parts[1].function_response.response


def test_no_tools_or_usage(client, context):
    context.tools = type(context.tools)([])
    client.models.generate_content.return_value = _response(types.Part(text="Done"), usage=False)
    trace = GeminiAdapter().run(context)
    assert trace.final_answer == "Done"
    assert trace.total_tokens is None
    assert client.models.generate_content.call_args.kwargs["config"].tools is None


def test_round_limit_closes_client(client, context, monkeypatch):
    monkeypatch.setattr(gemini_adapter, "_MAX_ROUNDS", 2)
    client.models.generate_content.return_value = _response(_call())
    trace = GeminiAdapter().run(context)
    assert client.models.generate_content.call_count == 2
    assert trace.final_answer is None
    client.close.assert_called_once()


def test_empty_candidate_is_reported_and_client_closed(client, context):
    client.models.generate_content.return_value = types.GenerateContentResponse()
    with pytest.raises(RuntimeError, match="no candidate content"):
        GeminiAdapter().run(context)
    client.close.assert_called_once()


def test_client_is_closed_on_api_error(client, context):
    client.models.generate_content.side_effect = RuntimeError("API failed")
    with pytest.raises(RuntimeError, match="API failed"):
        GeminiAdapter().run(context)
    client.close.assert_called_once()


def test_missing_sdk_is_actionable(monkeypatch):
    original_import = builtins.__import__

    def without_genai(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "google" and "genai" in fromlist:
            raise ImportError("No SDK")
        return original_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", without_genai)
    with pytest.raises(GeminiConfigurationError, match="uv sync --extra gemini"):
        gemini_adapter._build_client()


def test_missing_credentials_are_actionable(monkeypatch):
    monkeypatch.setattr("dotenv.load_dotenv", lambda: None)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(GeminiConfigurationError, match="GEMINI_API_KEY or GOOGLE_API_KEY"):
        gemini_adapter._build_client()


def test_google_api_key_takes_precedence(monkeypatch):
    from google import genai

    monkeypatch.setattr("dotenv.load_dotenv", lambda: None)
    monkeypatch.setenv("GOOGLE_API_KEY", "google-test-key")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    constructor = MagicMock()
    monkeypatch.setattr(genai, "Client", constructor)
    assert gemini_adapter._build_client() is constructor.return_value
    constructor.assert_called_once_with(api_key="google-test-key", vertexai=False)


def test_cli_lists_and_builds_gemini_without_creating_a_client(monkeypatch):
    build_client = MagicMock(side_effect=AssertionError("Unexpected client creation"))
    monkeypatch.setattr(gemini_adapter, "_build_client", build_client)
    adapter = _build_adapter("gemini:test-model")
    assert isinstance(adapter, GeminiAdapter)
    assert adapter._model == "test-model"
    assert _build_adapter("gemini")._model == "gemini-3.5-flash-lite"
    result = CliRunner().invoke(app, ["list", "adapters", "--json"])
    assert result.exit_code == 0, result.output
    assert "gemini" in {row["adapter"] for row in json.loads(result.output)}
    build_client.assert_not_called()


@pytest.mark.parametrize("command", ["task", "all"])
def test_cli_unknown_adapter_message_includes_gemini(command):
    args = ["run", command, "--adapter", "unknown"]
    if command == "task":
        args.extend(["--task", "JOB_USR_001", "--env", "env_01"])
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1
    assert "gemini:MODEL" in result.output


def test_cli_configuration_error_has_clear_output(monkeypatch, tmp_path):
    def missing_client():
        raise GeminiConfigurationError("Set GEMINI_API_KEY")

    monkeypatch.setattr(gemini_adapter, "_build_client", missing_client)
    result = CliRunner().invoke(
        app,
        [
            "run",
            "task",
            "--task",
            "JOB_USR_001",
            "--env",
            "env_01",
            "--adapter",
            "gemini:test-model",
            "--output",
            str(tmp_path),
            "--no-report",
        ],
    )
    assert result.exit_code == 1
    assert "Set GEMINI_API_KEY" in result.output
    assert isinstance(result.exception, SystemExit)


def test_cli_run_writes_scored_result_and_trace(client, tmp_path):
    client.models.generate_content.side_effect = [
        _response(_call("slurm__job_details", {"job_id": "891234"})),
        _response(types.Part(text="Job 891234 failed because it ran out of memory.")),
    ]
    result = CliRunner().invoke(
        app,
        [
            "run",
            "task",
            "--task",
            "JOB_USR_001",
            "--env",
            "env_01",
            "--adapter",
            "gemini:test-model",
            "--output",
            str(tmp_path),
            "--no-report",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "aggregate_score=" in result.output
    traces = list(tmp_path.rglob("*_trace.json"))
    assert len(traces) == 1
    trace = Trace.model_validate_json(traces[0].read_text(encoding="utf-8"))
    assert trace.adapter_name == "gemini"
    assert trace.total_tokens == 24
    assert trace.steps[0].tool_call.arguments == {"job_id": "891234"}
