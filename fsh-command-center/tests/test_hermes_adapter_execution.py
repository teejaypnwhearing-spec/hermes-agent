"""
HermesAdapter execution regression tests.

These tests protect the command shape and failure handling required for
Hermes-routed FSH tasks. They verify that:

1. The adapter uses `hermes-agent --query` (NOT `hermes run <skill>`)
2. ALL hermes tools/functions are preserved (no toolset restrictions)
3. approval_token is passed through the environment
4. All error modes produce structured FSHTaskResult
5. The approval gate works correctly for protected skills
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

FSH_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(FSH_ROOT))

from adapters.base import FSHTask, ApprovalRequiredError, PillarIsolationError
from adapters.hermes_adapter import (
    HermesAdapter,
    PROTECTED_SKILL_PREFIXES,
    HERMES_PILLARS,
    API_KEY_ENV_VARS,
    _DEFAULT_MAX_TURNS,
    _DEFAULT_TIMEOUT,
)


# ── Helpers ───────────────────────────────────────────────────────────

class TestHermesAdapterExecution:
    """Full execution path tests for HermesAdapter."""

    def _task(self, **overrides) -> FSHTask:
        defaults = dict(
            schema_version   = "1.0.1",
            task_id          = "00000000-0000-0000-0000-000000000099",
            task_type        = "content_script_gen",
            pillar           = "content",
            objective        = "Write a TikTok script about wholesale real estate",
            approval_level   = 0,
            execution_engine = "hermes",
        )
        defaults.update(overrides)
        return FSHTask(**defaults)

    def _skills_root(self, tmp_path: Path, skill_name: str = "content-script-gen") -> Path:
        skill_dir = tmp_path / skill_name
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text("# Test skill\n", encoding="utf-8")
        return tmp_path

    def _set_api_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OPENROUTER_API_KEY", "test-or-key-12345")
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    def _fake_run_success(self, stdout: str = "Skill executed successfully"):
        """Return a fake subprocess.run that simulates success."""
        def fake_run(command, **kwargs):
            return SimpleNamespace(returncode=0, stdout=stdout, stderr="")
        return fake_run

    def _capture_run(self):
        """Return a fake subprocess.run that captures the command/kwargs."""
        captured = {}
        def fake_run(command, **kwargs):
            captured["command"] = command
            captured["kwargs"] = kwargs
            return SimpleNamespace(returncode=0, stdout="Result OK", stderr="")
        return fake_run, captured

    # ── Binary defaults ──────────────────────────────────────────────

    def test_default_binary_is_hermes_agent(self):
        """The default binary must be 'hermes-agent', not 'hermes'."""
        adapter = HermesAdapter()
        assert adapter.hermes_bin == "hermes-agent"

    def test_default_max_turns_preserves_tool_usage(self):
        """max_turns must be generous enough for multi-step tool workflows."""
        adapter = HermesAdapter()
        assert adapter.max_turns >= 15, (
            f"max_turns={adapter.max_turns} is too low for multi-step tool usage; "
            f"minimum 15, recommended {_DEFAULT_MAX_TURNS}"
        )

    def test_default_timeout_is_reasonable(self):
        adapter = HermesAdapter()
        assert adapter.timeout_seconds >= 120

    # ── Command shape ────────────────────────────────────────────────

    def test_execute_uses_hermes_agent_query(self, tmp_path, monkeypatch):
        """Execute must call `hermes-agent --query`, not `hermes run`."""
        self._set_api_key(monkeypatch)
        fake_run, captured = self._capture_run()
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        result = adapter.execute(self._task())

        assert result.success is True
        cmd = captured["command"]
        assert cmd[0] == "hermes-agent", f"Expected 'hermes-agent', got '{cmd[0]}'"
        assert "--query" in cmd, "Missing --query flag"
        assert "--max-turns" in cmd, "Missing --max-turns flag"

    def test_execute_never_uses_invalid_run_subcommand(self, tmp_path, monkeypatch):
        """The `hermes run` subcommand does not exist — must never appear."""
        self._set_api_key(monkeypatch)
        fake_run, captured = self._capture_run()
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        adapter.execute(self._task())

        cmd = captured["command"]
        # Must NOT be ["hermes", "run", ...]
        assert cmd[:2] != ["hermes", "run"], "Must not use 'hermes run' subcommand"
        assert "run" not in cmd, "'run' must not appear in command"

    def test_execute_does_not_restrict_toolsets(self, tmp_path, monkeypatch):
        """ALL tools must be available — no --enabled-toolsets or --disabled-toolsets by default."""
        self._set_api_key(monkeypatch)
        fake_run, captured = self._capture_run()
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        adapter.execute(self._task())

        cmd = captured["command"]
        assert "--enabled-toolsets" not in cmd, (
            "Default invocation must NOT restrict enabled_toolsets"
        )
        assert "--disabled-toolsets" not in cmd, (
            "Default invocation must NOT restrict disabled_toolsets"
        )

    def test_query_contains_skill_name_and_objective(self, tmp_path, monkeypatch):
        """The --query value must reference the skill and task objective."""
        self._set_api_key(monkeypatch)
        fake_run, captured = self._capture_run()
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        adapter.execute(self._task(objective="Analyze 123 Main St for wholesale"))

        cmd = captured["command"]
        query_idx = cmd.index("--query") + 1
        query_value = cmd[query_idx]
        assert "content-script-gen" in query_value, "Query must reference skill name"
        assert "Analyze 123 Main St" in query_value, "Query must include objective"

    def test_model_flag_passed_when_configured(self, tmp_path, monkeypatch):
        """If adapter has a model override, it should be passed via --model."""
        self._set_api_key(monkeypatch)
        fake_run, captured = self._capture_run()
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(
            skills_root=self._skills_root(tmp_path),
            model="anthropic/claude-sonnet-4-20250514",
        )
        adapter.execute(self._task())

        cmd = captured["command"]
        assert "--model" in cmd
        model_idx = cmd.index("--model") + 1
        assert cmd[model_idx] == "anthropic/claude-sonnet-4-20250514"

    def test_no_model_flag_when_not_configured(self, tmp_path, monkeypatch):
        """Without a model override, --model must NOT appear."""
        self._set_api_key(monkeypatch)
        fake_run, captured = self._capture_run()
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        adapter.execute(self._task())

        cmd = captured["command"]
        assert "--model" not in cmd

    # ── Approval gate ────────────────────────────────────────────────

    def test_protected_skill_raises_approval_required(self, tmp_path, monkeypatch):
        """Protected skills with approval_level >= 1 must raise ApprovalRequiredError."""
        self._set_api_key(monkeypatch)

        # Should NOT be called — error raised before subprocess
        monkeypatch.setattr(subprocess, "run", lambda *a, **k: None)

        # Create skill directory for a protected skill
        adapter = HermesAdapter(
            skills_root=self._skills_root(tmp_path, "gridline-seller-outreach"),
        )
        task = self._task(
            task_type="gridline_seller_outreach",
            pillar="gridline",
            approval_level=1,
            compliance_flags=["rcw_18_85", "pii"],
            idempotency_key="idem-test-001",
        )

        with pytest.raises(ApprovalRequiredError) as exc_info:
            adapter.execute(task)

        assert exc_info.value.approval_level >= 1
        assert "gridline-seller-outreach" in exc_info.value.reason

    def test_unprotected_skill_skips_approval_gate(self, tmp_path, monkeypatch):
        """Non-protected skills should execute even with approval_level=1."""
        self._set_api_key(monkeypatch)
        monkeypatch.setattr(subprocess, "run", self._fake_run_success())

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        # content_script_gen is NOT in PROTECTED_SKILL_PREFIXES
        task = self._task(approval_level=1)

        result = adapter.execute(task)
        assert result.success is True

    def test_protected_skill_with_level_0_executes(self, tmp_path, monkeypatch):
        """Protected skills with approval_level=0 should execute (no gate hit)."""
        self._set_api_key(monkeypatch)
        monkeypatch.setattr(subprocess, "run", self._fake_run_success())

        adapter = HermesAdapter(
            skills_root=self._skills_root(tmp_path, "gridline-seller-outreach"),
        )
        task = self._task(
            task_type="gridline_seller_outreach",
            pillar="gridline",
            approval_level=0,
        )

        result = adapter.execute(task)
        assert result.success is True

    # ── Error handling ───────────────────────────────────────────────

    def test_missing_api_key_returns_structured_error(self, tmp_path, monkeypatch):
        """Without an API key, the adapter must return a structured error, not crash."""
        monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

        # subprocess should never be called
        def fail_run(*args, **kwargs):
            pytest.fail("subprocess.run should not be called without an API key")
        monkeypatch.setattr(subprocess, "run", fail_run)

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        result = adapter.execute(self._task())

        assert result.success is False
        assert result.error_detail["error_class"] == "missing_api_key"
        assert result.error_detail["required_any_of"] == list(API_KEY_ENV_VARS)

    def test_binary_not_found_returns_structured_error(self, tmp_path, monkeypatch):
        """FileNotFoundError from subprocess must produce structured error."""
        self._set_api_key(monkeypatch)

        def fake_run(*args, **kwargs):
            raise FileNotFoundError("hermes-agent not found")
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        result = adapter.execute(self._task())

        assert result.success is False
        assert result.error_detail["error_class"] == "binary_not_found"
        assert "hermes-agent" in result.error_detail["binary"]

    def test_timeout_returns_structured_error(self, tmp_path, monkeypatch):
        """TimeoutExpired from subprocess must produce structured error."""
        self._set_api_key(monkeypatch)

        def fake_run(command, **kwargs):
            raise subprocess.TimeoutExpired(cmd=command, timeout=kwargs["timeout"])
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(
            skills_root=self._skills_root(tmp_path),
            timeout_seconds=42,
        )
        result = adapter.execute(self._task())

        assert result.success is False
        assert result.error_detail["error_class"] == "timeout"
        assert result.error_detail["timeout_seconds"] == 42

    def test_nonzero_exit_returns_structured_error(self, tmp_path, monkeypatch):
        """Non-zero exit code must produce structured error with stderr."""
        self._set_api_key(monkeypatch)

        def fake_run(command, **kwargs):
            return SimpleNamespace(returncode=1, stdout="", stderr="Error: skill failed")
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        result = adapter.execute(self._task())

        assert result.success is False
        assert result.error_detail["error_class"] == "execution_error"
        assert result.error_detail["returncode"] == 1

    def test_skill_not_found_returns_structured_error(self, tmp_path, monkeypatch):
        """Missing skill directory must produce skill_not_found error."""
        self._set_api_key(monkeypatch)

        # Create skills_root WITHOUT the matching skill
        empty_root = tmp_path / "no_skills"
        empty_root.mkdir()

        adapter = HermesAdapter(skills_root=empty_root)
        result = adapter.execute(self._task())

        assert result.success is False
        assert result.error_detail["error_class"] == "skill_not_found"

    def test_subprocess_error_returns_structured_error(self, tmp_path, monkeypatch):
        """Generic SubprocessError must be caught and structured."""
        self._set_api_key(monkeypatch)

        def fake_run(command, **kwargs):
            raise subprocess.SubprocessError("pipe broken")
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        result = adapter.execute(self._task())

        assert result.success is False
        assert result.error_detail["error_class"] == "subprocess_error"

    # ── Environment and approval_token ────────────────────────────────

    def test_approval_token_is_passed_through_env(self, tmp_path, monkeypatch):
        """approval_token kwarg must be passed as FSH_APPROVAL_TOKEN env var."""
        self._set_api_key(monkeypatch)
        fake_run, captured = self._capture_run()
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        adapter.execute(self._task(), approval_token="approval-abc-123")

        assert captured["kwargs"]["env"]["FSH_APPROVAL_TOKEN"] == "approval-abc-123"

    def test_no_approval_token_env_when_none(self, tmp_path, monkeypatch):
        """FSH_APPROVAL_TOKEN must not be set when approval_token is None."""
        self._set_api_key(monkeypatch)
        fake_run, captured = self._capture_run()
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        adapter.execute(self._task())

        assert "FSH_APPROVAL_TOKEN" not in captured["kwargs"]["env"]

    def test_fsh_context_env_vars_set(self, tmp_path, monkeypatch):
        """FSH_TASK_ID, FSH_PILLAR, FSH_TASK_TYPE, FSH_OBJECTIVE must be set."""
        self._set_api_key(monkeypatch)
        fake_run, captured = self._capture_run()
        monkeypatch.setattr(subprocess, "run", fake_run)

        # Create skill dir matching the task_type: gridline_daily_review -> gridline-daily-review
        adapter = HermesAdapter(
            skills_root=self._skills_root(tmp_path, "gridline-daily-review"),
        )
        adapter.execute(self._task(
            task_id="test-task-123",
            pillar="gridline",
            task_type="gridline_daily_review",
            objective="Review daily leads",
        ))

        env = captured["kwargs"]["env"]
        assert env["FSH_TASK_ID"] == "test-task-123"
        assert env["FSH_PILLAR"] == "gridline"
        assert env["FSH_TASK_TYPE"] == "gridline_daily_review"
        assert env["FSH_OBJECTIVE"] == "Review daily leads"

    # ── Output parsing ────────────────────────────────────────────────

    def test_stdout_parser_removes_progress_noise(self, tmp_path, monkeypatch):
        """The output parser must strip [INFO], [DEBUG], emoji lines, etc."""
        self._set_api_key(monkeypatch)

        def fake_run(command, **kwargs):
            return SimpleNamespace(
                returncode=0,
                stdout="[INFO] booting agent\nRunning skill content-script-gen\nFinal clean output here\n",
                stderr="",
            )
        monkeypatch.setattr(subprocess, "run", fake_run)

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        result = adapter.execute(self._task())

        assert result.success is True
        # [INFO] and "Running" lines should be stripped
        assert "[INFO]" not in result.result_summary

    def test_success_result_has_no_error_detail(self, tmp_path, monkeypatch):
        """Successful execution must have error_detail=None."""
        self._set_api_key(monkeypatch)
        monkeypatch.setattr(subprocess, "run", self._fake_run_success())

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        result = adapter.execute(self._task())

        assert result.success is True
        assert result.error_detail is None

    def test_result_summary_truncated_at_2000_chars(self, tmp_path, monkeypatch):
        """Success result_summary must be truncated at 2000 chars."""
        self._set_api_key(monkeypatch)

        long_output = "x" * 5000
        monkeypatch.setattr(subprocess, "run", self._fake_run_success(stdout=long_output))

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        result = adapter.execute(self._task())

        assert result.success is True
        assert len(result.result_summary) <= 2000

    # ── translate_out ────────────────────────────────────────────────

    def test_translate_out_produces_correct_envelope(self, tmp_path, monkeypatch):
        """translate_out must produce the wire envelope with adapter name."""
        self._set_api_key(monkeypatch)
        monkeypatch.setattr(subprocess, "run", self._fake_run_success())

        adapter = HermesAdapter(skills_root=self._skills_root(tmp_path))
        task = self._task()
        result = adapter.execute(task)
        envelope = adapter.translate_out(result)

        assert envelope["adapter"] == "hermes"
        assert envelope["task_id"] == task.task_id
        assert envelope["success"] is True
        assert "result_summary" in envelope
        assert "completed_at" in envelope
