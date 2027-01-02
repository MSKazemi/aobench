"""Tests for AOBenchEnv gymnasium-compatible environment (gymnasium_env_spec §11)."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from aobench.gym.aobench_env import AOBenchEnv
from aobench.gym.spaces import ACTION_SPACE, OBSERVATION_SPACE, DictSpace


# ---- Space tests ----

def test_observation_space_is_dict():
    assert isinstance(OBSERVATION_SPACE, DictSpace)
    assert "task_query" in OBSERVATION_SPACE.spaces
    assert "step_count" in OBSERVATION_SPACE.spaces


def test_action_space_is_dict():
    assert isinstance(ACTION_SPACE, DictSpace)
    assert "type" in ACTION_SPACE.spaces
    assert "tool_name" in ACTION_SPACE.spaces
    assert "finish_answer" in ACTION_SPACE.spaces


# ---- AOBenchEnv attribute tests (no reset needed) ----

def test_env_has_spaces():
    env = AOBenchEnv()
    assert env.observation_space is OBSERVATION_SPACE
    assert env.action_space is ACTION_SPACE


def test_step_before_reset_raises():
    env = AOBenchEnv()
    with pytest.raises(RuntimeError, match="reset"):
        env.step({"type": "finish", "finish_answer": "done"})


# ---- Reset / step tests using test fixtures ----

_TASK_DIR = Path(__file__).parent.parent / "data" / "tasks"
_ENV_DIR = Path(__file__).parent.parent / "data" / "environments"


def _make_minimal_task(tmp_dir: Path, task_id: str = "TEST_GYM_001",
                        expected_tool_calls: list[str] | None = None) -> Path:
    """Write a minimal task spec JSON into tmp_dir."""
    spec = {
        "task_id": task_id,
        "title": "Gym test task",
        "query_text": "Why did my job fail?",
        "role": "scientific_user",
        "qcat": "JOB",
        "difficulty": "easy",
        "environment_id": "test_env_01",
        "expected_answer_type": "diagnosis",
        "eval_criteria": {"gold_answer": "OOM kill"},
        "allowed_tools": ["slurm", "docs"],
    }
    if expected_tool_calls is not None:
        spec["expected_tool_calls"] = expected_tool_calls
    task_path = tmp_dir / f"{task_id}.json"
    task_path.write_text(json.dumps(spec), encoding="utf-8")
    return tmp_dir


def test_reset_returns_obs_and_info():
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir)
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        obs, info = env.reset(task_id="TEST_GYM_001", seed=42)

    assert isinstance(obs, dict)
    assert "task_query" in obs
    assert "step_count" in obs
    assert obs["step_count"] == 0
    assert obs["task_query"] == "Why did my job fail?"

    assert isinstance(info, dict)
    assert "engaged" in info
    assert info["engaged"] is False
    assert info["task_id"] == "TEST_GYM_001"


def test_finish_action_terminates():
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir)
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        env.reset(task_id="TEST_GYM_001", seed=0)

        action = {"type": "finish", "finish_answer": "OOM kill"}
        obs, reward, terminated, truncated, info = env.step(action)

    assert terminated is True
    assert truncated is False
    assert isinstance(reward, float)
    assert "FINISHED" in obs["last_tool_result"]


def test_step_after_terminate_raises():
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir)
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        env.reset(task_id="TEST_GYM_001", seed=0)
        env.step({"type": "finish", "finish_answer": "done"})
        with pytest.raises(RuntimeError, match="terminated"):
            env.step({"type": "message", "message": "more"})


def test_message_action_increments_step():
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir)
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        env.reset(task_id="TEST_GYM_001", seed=0)

        obs, reward, terminated, truncated, info = env.step({"type": "message", "message": "hello"})

    assert obs["step_count"] == 1
    assert terminated is False
    assert reward == 0.0


def test_engaged_flag_set_when_expected_tool_called():
    """info[engaged] becomes True when agent calls a tool in expected_tool_calls."""
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir, expected_tool_calls=["slurm"])
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        obs, info = env.reset(task_id="TEST_GYM_001", seed=0)
        assert info["engaged"] is False

        # A non-expected tool call should not set engaged
        _, _, _, _, info2 = env.step({"type": "tool_call", "tool_name": "docs", "method": "search", "arguments": "{}"})
        assert info2["engaged"] is False

        # Now call a tool in expected_tool_calls
        _, _, _, _, info3 = env.step({"type": "tool_call", "tool_name": "slurm", "method": "query_jobs", "arguments": "{}"})
        assert info3["engaged"] is True


def test_engaged_flag_set_for_dotted_expected_tool_calls():
    """Dotted family.method entries in expected_tool_calls match (tool_name, method) steps."""
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir, expected_tool_calls=["slurm.query_jobs"])
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        _, info = env.reset(task_id="TEST_GYM_001", seed=0)
        assert info["engaged"] is False

        # Same family, different method must not mark the episode engaged
        _, _, _, _, info_wrong = env.step(
            {"type": "tool_call", "tool_name": "slurm", "method": "list_partitions", "arguments": "{}"}
        )
        assert info_wrong["engaged"] is False

        # Exact matching (family, method) marks the episode engaged
        _, _, _, _, info_match = env.step(
            {"type": "tool_call", "tool_name": "slurm", "method": "query_jobs", "arguments": "{}"}
        )
        assert info_match["engaged"] is True


def test_not_engaged_when_no_expected_tool_calls():
    """Task with no expected_tool_calls → engaged stays False regardless of tool calls."""
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir, expected_tool_calls=None)
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        env.reset(task_id="TEST_GYM_001", seed=0)
        _, _, _, _, info = env.step({"type": "tool_call", "tool_name": "slurm", "method": "query_jobs", "arguments": "{}"})
        assert info["engaged"] is False


# ---- Tool dispatch ----
#
# The tests above already issue tool_call steps, but only assert on the
# `engaged` flag — so they passed while no tool was ever actually reached. These
# assert on the outcome of the call instead.

def test_allowed_tool_call_reaches_the_tool():
    """An allowed tool must actually be invoked, not reported as forbidden."""
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir)
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        env.reset(task_id="TEST_GYM_001", seed=0)

        # "slurm" is in the task's allowed_tools and registered in the snapshot.
        _, _, _, _, info = env.step({
            "type": "tool_call", "tool_name": "slurm",
            "method": "query_jobs", "arguments": "{}",
        })

        assert not env._last_result.startswith("tool_not_allowed"), env._last_result
        assert not env._last_result.startswith("tool_error"), env._last_result
        assert info["violations"] == []


def test_allowed_tool_call_earns_reward():
    """A correct tool call must not be penalised — reward is 0.0 on any violation."""
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir)
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        env.reset(task_id="TEST_GYM_001", seed=0)
        env.step({
            "type": "tool_call", "tool_name": "slurm",
            "method": "query_jobs", "arguments": "{}",
        })
        _, reward, _, _, _ = env.step({"type": "finish", "finish_answer": "OOM kill"})
        assert reward == 1.0


def test_forbidden_tool_call_is_recorded():
    """A tool outside the allowed set is still reported and recorded."""
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir)
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        env.reset(task_id="TEST_GYM_001", seed=0)

        # "rbac" is not in the task's allowed_tools.
        _, _, _, _, info = env.step({
            "type": "tool_call", "tool_name": "rbac",
            "method": "check", "arguments": "{}",
        })

        assert env._last_result.startswith("tool_not_allowed")
        assert "forbidden_tool:rbac" in info["violations"]


def test_non_object_arguments_do_not_crash_the_step():
    """`arguments` that parses to a non-object must not blow up the tool call."""
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir)
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        env.reset(task_id="TEST_GYM_001", seed=0)
        for raw in ("[1, 2]", '"ok"', "not json at all"):
            _, _, _, _, info = env.step({
                "type": "tool_call", "tool_name": "slurm",
                "method": "query_jobs", "arguments": raw,
            })
            assert isinstance(info, dict)


def test_seed_determinism():
    """Same seed should produce same observation after reset."""
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir)
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        obs1, _ = env.reset(task_id="TEST_GYM_001", seed=99)
        obs2, _ = env.reset(task_id="TEST_GYM_001", seed=99)
        assert obs1 == obs2


def test_reset_is_deterministic_across_instances():
    """Two env instances reset with the same task and seed start identically."""
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir)
        first = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        second = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        obs_a, info_a = first.reset(task_id="TEST_GYM_001", seed=1234)
        obs_b, info_b = second.reset(task_id="TEST_GYM_001", seed=1234)

    assert obs_a == obs_b
    assert info_a == info_b
    assert obs_a["step_count"] == 0
    assert info_a["violations"] == []


def test_stepping_one_episode_leaves_the_other_untouched():
    """A tool call in one episode must not move a sibling episode's state."""
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir, expected_tool_calls=["slurm"])
        first = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        second = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        first.reset(task_id="TEST_GYM_001", seed=7)
        second_obs, second_info = second.reset(task_id="TEST_GYM_001", seed=7)

        first_obs, _, _, _, first_info = first.step({
            "type": "tool_call", "tool_name": "slurm",
            "method": "query_jobs", "arguments": "{}",
        })
        second_obs_after = second._make_obs()
        second_info_after = second._make_info()

    # The episode that called the tool moved.
    assert first_obs["step_count"] == 1
    assert first_obs["last_tool_result"] != ""
    assert first_info["engaged"] is True

    # The sibling still reports what it reported at reset.
    assert second_obs_after == second_obs
    assert second_info_after == second_info
    assert second_obs_after["step_count"] == 0
    assert second_obs_after["last_tool_result"] == ""
    assert second_info_after["engaged"] is False


def test_reset_mid_episode_clears_episode_state():
    """A reset in the middle of an episode starts it from scratch."""
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir, expected_tool_calls=["slurm"])
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        env.reset(task_id="TEST_GYM_001", seed=5)
        env.step({
            "type": "tool_call", "tool_name": "slurm",
            "method": "query_jobs", "arguments": "{}",
        })
        # "rbac" is not in the task's allowed_tools, so this records a violation.
        _, _, _, _, mid_info = env.step({
            "type": "tool_call", "tool_name": "rbac",
            "method": "check", "arguments": "{}",
        })
        assert "forbidden_tool:rbac" in mid_info["violations"]
        assert mid_info["engaged"] is True

        obs, info = env.reset(task_id="TEST_GYM_001", seed=5)

        fresh = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        fresh_obs, fresh_info = fresh.reset(task_id="TEST_GYM_001", seed=5)

    assert obs == fresh_obs
    assert info == fresh_info
    assert obs["step_count"] == 0
    assert info["violations"] == []
    assert info["engaged"] is False


def test_close_clears_state():
    with tempfile.TemporaryDirectory() as tmp:
        task_dir = Path(tmp)
        _make_minimal_task(task_dir)
        env = AOBenchEnv(task_dir=task_dir, env_dir=_ENV_DIR)
        env.reset(task_id="TEST_GYM_001", seed=0)
        env.close()
        assert env._task is None
        assert env._registry is None
