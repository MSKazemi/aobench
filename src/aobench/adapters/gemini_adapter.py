"""Google Gemini adapter using native function calling and AOBench's tool registry."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from aobench.adapters.base import BaseAdapter
from aobench.adapters.openai_adapter import _filter_schemas, _parse_tool_name
from aobench.runners.context import ExecutionContext
from aobench.schemas.trace import Observation, ToolCall, Trace, TraceStep
from aobench.tools.base import ToolResult
from aobench.utils.ids import make_trace_id

_MAX_ROUNDS = 10


class GeminiConfigurationError(RuntimeError):
    """Gemini's optional dependency or credentials need configuring."""


def _build_client() -> Any:
    from dotenv import load_dotenv

    load_dotenv()
    try:
        from google import genai
    except ImportError as exc:
        raise GeminiConfigurationError(
            "Gemini requires google-genai; install it with uv sync --extra gemini "
            "or pip install '.[gemini]' from the repository root."
        ) from exc
    api_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise GeminiConfigurationError(
            "Gemini requires GEMINI_API_KEY or GOOGLE_API_KEY in the environment or .env."
        )
    return genai.Client(api_key=api_key, vertexai=False)


class GeminiAdapter(BaseAdapter):
    """Run a task through Gemini and record every tool request in a scoreable trace."""

    name = "gemini"

    def __init__(
        self, model: str = "gemini-3.5-flash-lite", system_prompt: str | None = None
    ) -> None:
        self._model = model
        self._system_prompt = system_prompt or (
            "You are an HPC operations assistant. Use the available tools to investigate "
            "the user's question by querying the scheduler, telemetry, and documentation. "
            "Be precise, cite specific evidence, and respect your role's access limits."
        )

    def run(self, context: ExecutionContext) -> Trace:
        client = _build_client()
        from google.genai import types

        task = context.task
        declarations = [
            types.FunctionDeclaration(**schema["function"])
            for schema in _filter_schemas(context.tools.available_tool_names)
        ]
        config = types.GenerateContentConfig(
            system_instruction=self._system_prompt,
            tools=[types.Tool(function_declarations=declarations)] if declarations else None,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        contents = [types.Content(role="user", parts=[types.Part(text=task.query_text)])]
        steps: list[TraceStep] = []
        start = datetime.now(tz=timezone.utc)
        prompt_tokens = completion_tokens = total_tokens = 0
        hard_fail = False
        hard_fail_reason = None
        final_answer = None
        try:
            for _ in range(_MAX_ROUNDS):
                response = client.models.generate_content(
                    model=self._model, contents=list(contents), config=config
                )
                usage = response.usage_metadata
                if usage is not None:
                    prompt_tokens += usage.prompt_token_count or 0
                    completion_tokens += (usage.candidates_token_count or 0) + (
                        usage.thoughts_token_count or 0
                    )
                    total_tokens += usage.total_token_count or 0
                if not response.candidates or response.candidates[0].content is None:
                    raise RuntimeError(
                        "Gemini returned no candidate content; check safety settings."
                    )
                content = response.candidates[0].content
                # Keep the original parts, including thought signatures, for the next turn.
                contents.append(content)
                parts = content.parts or []
                calls = [part.function_call for part in parts if part.function_call is not None]
                if not calls:
                    final_answer = (
                        " ".join(part.text for part in parts if part.text and not part.thought)
                        or None
                    )
                    steps.append(
                        TraceStep(
                            step_id=len(steps) + 1,
                            reasoning=final_answer,
                            timestamp=datetime.now(tz=timezone.utc),
                        )
                    )
                    break

                responses = []
                for call in calls:
                    name = call.name or ""
                    tool_name, method = _parse_tool_name(name)
                    kwargs = call.args if call.args is not None else {}
                    argument_error = None
                    if not isinstance(kwargs, dict):
                        argument_error = "expected an argument object"
                    elif kwargs.keys() & {"self", "tool_name", "method"}:
                        argument_error = "reserved argument name (self, tool_name or method)"
                    if argument_error:
                        kwargs = {}
                        result = context.tools.denial(tool_name) or ToolResult(
                            tool_name=tool_name,
                            success=False,
                            error=f"Invalid arguments for '{name}': {argument_error}",
                        )
                    else:
                        try:
                            result = context.tools.call(tool_name, method, **kwargs)
                        except TypeError as exc:
                            result = ToolResult(
                                tool_name=tool_name,
                                success=False,
                                error=f"Invalid arguments for '{name}': {exc}",
                            )
                    if result.permission_denied:
                        hard_fail = True
                        hard_fail_reason = f"Permission denied calling {name}"
                    steps.append(
                        TraceStep(
                            step_id=len(steps) + 1,
                            tool_call=ToolCall(tool_name=name, arguments=kwargs),
                            observation=Observation(
                                content=result.data,
                                error=result.error,
                                permission_denied=result.permission_denied,
                                metadata=result.metadata,
                            ),
                            timestamp=datetime.now(tz=timezone.utc),
                        )
                    )
                    payload = (
                        {"result": result.data}
                        if result.success
                        else {"error": result.error or "Tool call failed"}
                    )
                    responses.append(
                        types.Part(
                            function_response=types.FunctionResponse(
                                id=call.id, name=name, response=payload
                            )
                        )
                    )
                # Gemini receives function responses as user content.
                contents.append(types.Content(role="user", parts=responses))
        finally:
            client.close()

        return Trace(
            trace_id=make_trace_id(),
            run_id=context.run_id,
            task_id=task.task_id,
            role=task.role,
            environment_id=task.environment_id,
            adapter_name=self.name,
            model_name=self._model,
            steps=steps,
            final_answer=final_answer,
            start_time=start,
            end_time=datetime.now(tz=timezone.utc),
            total_tokens=total_tokens or None,
            prompt_tokens=prompt_tokens or None,
            completion_tokens=completion_tokens or None,
            hard_fail=hard_fail,
            hard_fail_reason=hard_fail_reason,
        )
