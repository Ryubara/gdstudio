"""GDStudio's Antigravity hook dispatcher (`.agents/hooks/dispatch.py`): camelCase protojson contract, tool mapping,
turn-level PreInvocation gating, Stop continuation, git stash refusal, and stdlib-only execution."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from hook_support import HOOKS

KIT = HOOKS.parents[1]
ANTIGRAVITY_HOOKS = KIT / ".agents" / "hooks"
DISPATCH_PATH = ANTIGRAVITY_HOOKS / "dispatch.py"


def _load_dispatcher():
    spec = importlib.util.spec_from_file_location("_gds_antigravity_dispatch", DISPATCH_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["_gds_antigravity_dispatch"] = module
    spec.loader.exec_module(module)
    return module


ag_dispatch = _load_dispatcher()
CONFIG = ag_dispatch.load_config(None)


def _pre_tool(name: str, args: dict[str, Any], cwd: Path) -> dict[str, Any]:
    payload = {
        "hookEventName": "PreToolUse",
        "cwd": str(cwd),
        "conversationId": "conv-1",
        "toolCall": {"id": "tc-1", "name": name, "args": args},
    }
    return ag_dispatch.answer(payload, CONFIG)


def test_hooks_json_is_valid_in_kit_and_game_template():
    for path in (KIT / ".agents" / "hooks.json", KIT / "templates" / "game" / ".agents" / "hooks.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        spec = data["gdstudio"]
        assert {"SessionStart", "PreInvocation", "PreToolUse", "PostToolUse", "Stop"} <= set(spec)
        assert spec["PreToolUse"][0]["matcher"] == "*"
        assert spec["PostToolUse"][0]["matcher"] == "run_command"


def test_pre_tool_use_refuses_dangerous_shell_commands_and_git_stash(repo: Path):
    for command in (
        "git push --force",
        "git stash",
        "git -C . stash push -m x",
        "gh issue comment 1 --body hi",
        "godot --path game",
    ):
        ans = _pre_tool("run_command", {"CommandLine": command}, repo)
        assert ans.get("decision") == "deny", command
        assert "reason" in ans and ans["reason"]
    assert _pre_tool("run_command", {"CommandLine": "git status"}, repo) == {}


def test_pre_tool_use_protects_files_on_write_and_edit(tmp_path: Path):
    env_file = tmp_path / ".env"
    assert _pre_tool("write_file", {"Path": str(env_file), "Content": "SECRET=1"}, tmp_path).get("decision") == "deny"
    assert (
        _pre_tool(
            "edit_file",
            {"Path": str(env_file), "Target": "a", "Replacement": "b"},
            tmp_path,
        ).get("decision")
        == "deny"
    )
    multi = _pre_tool(
        "edit_file",
        {
            "Path": str(tmp_path / "notes.txt"),
            "Edits": [{"Target": "x", "Replacement": '{"kind": "hu' + 'man"}'}],
        },
        tmp_path,
    )
    assert multi.get("decision") == "deny"
    assert _pre_tool("write_file", {"Path": str(tmp_path / "ok.txt"), "Content": "hello"}, tmp_path) == {}


def test_pre_tool_use_checks_invoke_subagent_types_and_helpers(workspace: Path):
    assert (
        _pre_tool("invoke_subagent", {"TypeName": "self", "Role": "Worker", "Prompt": "do x"}, workspace).get(
            "decision"
        )
        == "deny"
    )
    assert (
        _pre_tool("invoke_subagent", {"TypeName": "godot-engineer", "Role": "Eng", "Prompt": "do x"}, workspace).get(
            "decision"
        )
        == "deny"
    )
    assert (
        _pre_tool("invoke_subagent", {"TypeName": "research", "Role": "Researcher", "Prompt": "find x"}, workspace)
        == {}
    )
    assert (
        _pre_tool("invoke_subagent", {"TypeName": "reviewer", "Role": "Reviewer", "Prompt": "review #1"}, workspace)
        == {}
    )


def test_session_start_and_pre_invocation_use_inject_steps_and_gate_invocation_num(workspace: Path, repo: Path):
    start = ag_dispatch.answer({"hookEventName": "SessionStart", "cwd": str(repo)}, CONFIG)
    steps = start.get("injectSteps") or []
    assert steps and "systemMessage" in steps[0] and "systemMessage" in steps[0]["systemMessage"]
    assert "GDStudio workspace" in steps[0]["systemMessage"]["systemMessage"]

    first = ag_dispatch.answer({"hookEventName": "PreInvocation", "invocationNum": 0, "cwd": str(repo)}, CONFIG)
    assert (
        "injectSteps" in first and "GDStudio learning loop" in first["injectSteps"][0]["systemMessage"]["systemMessage"]
    )

    followup = ag_dispatch.answer({"hookEventName": "PreInvocation", "invocationNum": 1, "cwd": str(repo)}, CONFIG)
    assert followup == {}


def test_post_tool_use_never_overwrites_result(repo: Path):
    ans = ag_dispatch.answer(
        {
            "hookEventName": "PostToolUse",
            "cwd": str(repo),
            "toolCall": {"id": "tc-2", "name": "run_command", "args": {"CommandLine": "git status"}},
        },
        CONFIG,
    )
    assert ans == {} and "overwriteResult" not in ans


def test_stop_maps_continuation_active_and_returns_continue_or_allow(workspace: Path, repo: Path):
    queue = workspace / "scratch" / "kit-lessons-queue"
    queue.mkdir(parents=True)
    (queue / "pending.md").write_text("# Pending correction\n", encoding="utf-8")

    first = ag_dispatch.answer({"hookEventName": "Stop", "cwd": str(repo), "continuationActive": False}, CONFIG)
    assert first.get("decision") == "continue" and "pending.md" in first.get("reason", "")

    second = ag_dispatch.answer({"hookEventName": "Stop", "cwd": str(repo), "continuationActive": True}, CONFIG)
    assert second == {"decision": "allow"}


def test_dispatcher_runs_stdlib_only_and_fails_open_on_bad_json(repo: Path):
    payload = json.dumps(
        {
            "hookEventName": "PreToolUse",
            "cwd": str(repo),
            "toolCall": {"id": "1", "name": "run_command", "args": {"CommandLine": "git push --force"}},
        }
    )
    done = subprocess.run(
        [sys.executable, "-I", "-S", str(DISPATCH_PATH)],
        input=payload,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["decision"] == "deny"

    bad = subprocess.run(
        [sys.executable, "-I", "-S", str(DISPATCH_PATH)],
        input="{not json",
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert bad.returncode == 0
    assert json.loads(bad.stdout) == {}


def test_normalize_payload_forwards_subagent_identifiers_and_bars_hold_lift_and_merge(workspace: Path):
    folder = workspace / "ag_logs"
    folder.mkdir(parents=True)
    transcript = folder / "transcript.jsonl"
    now_stamp = "2099-01-01T00:00:00.000Z"  # only testing agent_id/agent_type bar before transcript lookup
    transcript.write_text(
        json.dumps(
            {
                "step_index": 1,
                "source": "USER_" + "EXPLICIT",
                "type": "USER_INPUT",
                "created_at": now_stamp,
                "content": "<USER_REQUEST>lift S-hold on #7</USER_REQUEST>",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    for extra in (
        {"agentId": "worker-1"},
        {"subagentId": "sub-1"},
        {"parentConversationId": "parent-conv"},
        {"isSubagent": True},
        {"agentType": "godot-engineer"},
        {"subagentType": "blender-artist"},
        {"agentName": "shepherd"},
    ):
        norm = ag_dispatch.normalize_payload(
            {"hookEventName": "PreToolUse", "cwd": str(workspace), "conversationId": "conv-2", **extra}
        )
        assert norm.get("agent_id") or norm.get("agent_type"), extra
        ans = ag_dispatch.answer(
            {
                "hookEventName": "PreToolUse",
                "cwd": str(workspace),
                "conversationId": "conv-2",
                "transcriptPath": str(transcript),
                "toolCall": {
                    "id": "tc-1",
                    "name": "run_command",
                    "args": {"CommandLine": "gh pr edit 7 --remove-label S-hold"},
                },
                **extra,
            },
            CONFIG,
        )
        assert ans.get("decision") == "deny", extra
        assert "only by the maintainer" in ans.get("reason", ""), extra

    merge_denied = ag_dispatch.answer(
        {
            "hookEventName": "PreToolUse",
            "cwd": str(workspace),
            "conversationId": "conv-2",
            "parentConversationId": "parent-conv",
            "toolCall": {"id": "tc-2", "name": "run_command", "args": {"CommandLine": "gh pr merge 7 --squash"}},
        },
        CONFIG,
    )
    assert merge_denied.get("decision") == "deny"
    assert "task agent" in merge_denied.get("reason", "")


def test_pre_tool_use_allows_coordinator_hold_lift_from_antigravity_transcript(workspace: Path, monkeypatch):
    from datetime import UTC, datetime

    from hook_support import patch

    patch(monkeypatch, "held", lambda target, repo, cwd: str(target) == "7")
    patch(monkeypatch, "origin_repo", lambda cwd: "Ryubara/gdstudio")

    folder = workspace / "ag_logs"
    folder.mkdir(parents=True)
    transcript = folder / "transcript.jsonl"
    now_stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    entries = [
        {
            "step_index": 1,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "created_at": now_stamp,
            "content": "Ready and waiting on S-hold: #7.",
        },
        {
            "step_index": 2,
            "source": "USER_" + "EXPLICIT",
            "type": "USER_INPUT",
            "created_at": now_stamp,
            "content": "<USER_REQUEST>\nYou have my permission to remove S-hold on everything waiting\n</USER_REQUEST>",
        },
    ]
    transcript.write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")

    payload = {
        "hookEventName": "PreToolUse",
        "cwd": str(workspace),
        "conversationId": "conv-coord",
        "transcriptPath": str(transcript),
        "toolCall": {
            "id": "tc-lift",
            "name": "run_command",
            "args": {"CommandLine": "gh pr edit 7 --remove-label S-hold"},
        },
    }
    assert ag_dispatch.answer(payload, CONFIG) == {}
    # Single-use: a second lift from the same approving timestamp is denied.
    assert ag_dispatch.answer(payload, CONFIG).get("decision") == "deny"
