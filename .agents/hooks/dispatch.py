"""GDStudio's Antigravity hook dispatcher: adapts Antigravity's camelCase protojson hook protocol to the kit's shared
guards package (`.claude/hooks/guards/`, docs/studio/hooks.md).

`.agents/hooks.json` sends every event here (a game repository through its `.agents/hooks/launch.py`). Each event is
translated to the shape the shared guards expect, then the answer is encoded strictly in Antigravity's camelCase
protojson contract (`decision: "deny"` for PreToolUse, `injectSteps` for SessionStart and PreInvocation at
`invocationNum == 0`, `decision: "continue"` / `"allow"` for Stop, `{}` for PostToolUse). If the dispatcher itself
breaks, it fails open with `{}` and exit code 0 so a broken guard never locks a session out.

Standard library only: hooks run under `uv run --no-project`.
"""

from __future__ import annotations

import json
import os
import sys
import tomllib
from pathlib import Path
from typing import Any

KIT = Path(__file__).resolve().parents[2]
CLAUDE_HOOKS = KIT / ".claude" / "hooks"
if str(CLAUDE_HOOKS) not in sys.path:
    sys.path.insert(0, str(CLAUDE_HOOKS))

import guards  # noqa: E402  (after the path insert, so `.claude/hooks/guards` is found)

DEFAULTS = CLAUDE_HOOKS / "hooks.toml"

# Git flags that consume the following word as an argument, so `git -C <dir> stash` still finds `stash`.
_GIT_VALUE_FLAGS = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env"})


def load_config(project_dir: Path | None) -> dict[str, Any]:
    """The kit's hooks.toml, with `.claude/hooks.local.toml` and `.agents/hooks.local.toml` replacing keys they set."""
    config = tomllib.loads(DEFAULTS.read_text(encoding="utf-8"))
    if project_dir is None:
        return config
    for folder in (".claude", ".agents"):
        local = project_dir / folder / "hooks.local.toml"
        if local.exists():
            for section, values in tomllib.loads(local.read_text(encoding="utf-8")).items():
                config.setdefault(section, {}).update(values)
    return config


def _default_cwd(payload: dict[str, Any]) -> str:
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd:
        return cwd
    paths = payload.get("workspacePaths")
    if isinstance(paths, list) and paths and isinstance(paths[0], str) and paths[0]:
        return paths[0]
    return str(KIT)


def _normalize_tool(tool_call: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Map an Antigravity `toolCall` (`name`, `args`) to the `(tool_name, tool_input)` the shared guards expect."""
    name = str(tool_call.get("name") or "")
    raw_args = tool_call.get("args")
    args: dict[str, Any] = raw_args if isinstance(raw_args, dict) else {}

    if name == "run_command":
        shell_name = "PowerShell" if os.name == "nt" else "Bash"
        return shell_name, {"command": str(args.get("CommandLine") or "")}
    if name == "write_file":
        return "Write", {"file_path": str(args.get("Path") or ""), "content": str(args.get("Content") or "")}
    if name == "edit_file":
        path = str(args.get("Path") or "")
        raw_edits = args.get("Edits")
        if isinstance(raw_edits, list) and raw_edits:
            edits = [
                {"old_string": str(e.get("Target") or ""), "new_string": str(e.get("Replacement") or "")}
                for e in raw_edits
                if isinstance(e, dict)
            ]
            return "MultiEdit", {"file_path": path, "edits": edits}
        return "Edit", {
            "file_path": path,
            "old_string": str(args.get("Target") or ""),
            "new_string": str(args.get("Replacement") or ""),
        }
    if name == "invoke_subagent":
        return "Agent", {
            "subagent_type": str(args.get("TypeName") or "general-purpose"),
            "prompt": str(args.get("Prompt") or ""),
            "description": str(args.get("Role") or ""),
        }
    if name == "read_file":
        return "Read", {"file_path": str(args.get("Path") or "")}
    return name, dict(args)


def normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Translate an Antigravity hook stdin payload (camelCase) into the guard payload shape."""
    event = str(payload.get("hookEventName") or "")
    out: dict[str, Any] = {
        "hook_event_name": "UserPromptSubmit" if event == "PreInvocation" else event,
        "cwd": _default_cwd(payload),
        "session_id": str(payload.get("conversationId") or ""),
        "transcript_path": str(payload.get("transcriptPath") or ""),
        "stop_hook_active": bool(payload.get("continuationActive", False)),
    }
    agent_id = (
        payload.get("agentId")
        or payload.get("subagentId")
        or payload.get("parentConversationId")
        or payload.get("agent_id")
    )
    if agent_id:
        out["agent_id"] = str(agent_id)
    elif payload.get("isSubagent"):
        out["agent_id"] = str(payload.get("conversationId") or "subagent")
    agent_type = (
        payload.get("agentType") or payload.get("subagentType") or payload.get("agentName") or payload.get("agent_type")
    )
    if agent_type:
        out["agent_type"] = str(agent_type)
    tool_call = payload.get("toolCall")
    if isinstance(tool_call, dict):
        tool_name, tool_input = _normalize_tool(tool_call)
        out["tool_name"] = tool_name
        out["tool_input"] = tool_input
    return out


def _git_subcommand(words: list[str]) -> str:
    """The subcommand word of a `git ...` command (skipping leading options and `-C <dir>` arguments)."""
    i = 1
    while i < len(words):
        word = words[i]
        if word in _GIT_VALUE_FLAGS:
            i += 2
            continue
        if word.startswith("-"):
            i += 1
            continue
        return word
    return ""


def check_git_stash(command: str) -> list[str]:
    """Refuse `git stash`, matching `.claude/settings.json`'s `permissions.deny` rule."""
    if not command:
        return []
    from guards.shell import program, segments

    for words in segments(command):
        if program(words) == "git" and _git_subcommand(words) == "stash":
            return [
                "`git stash` is refused by GDStudio hooks: keep work on your branch or in scratch/, never in a stash"
            ]
    return []


def _inject_system_message(text: str) -> dict[str, Any]:
    return {"injectSteps": [{"systemMessage": {"systemMessage": text}}]}


def answer(payload: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """The Antigravity camelCase JSON answer for one hook input."""
    event = str(payload.get("hookEventName") or "")
    norm = normalize_payload(payload)

    if event == "PreToolUse":
        reasons = guards.pre_tool_use(norm, config)
        if norm.get("tool_name") in guards.SHELL_TOOLS:
            reasons = list(
                dict.fromkeys([*reasons, *check_git_stash((norm.get("tool_input") or {}).get("command", ""))])
            )
        warnings = guards.take_warnings()
        if reasons:
            text = "Refused by GDStudio's hooks:\n" + "\n".join(f"- {r}" for r in reasons)
            return {"decision": "deny", "reason": text}
        if warnings:
            sys.stderr.write(
                "GDStudio's hooks let this through unchecked:\n" + "\n".join(f"- {w}" for w in warnings) + "\n"
            )
        return {}

    if event == "PostToolUse":
        # Run for side effects (pulling local main checkouts after merges, starting worktree sweep). Never set
        # `overwriteResult`, which would replace the tool's stdout.
        note = guards.post_tool_use(norm, config)
        if note:
            sys.stderr.write(f"gdstudio hooks: {note}\n")
        return {}

    if event == "SessionStart":
        text = guards.session_start(norm, config)
        return _inject_system_message(text) if text else {}

    if event == "PreInvocation":
        # PreInvocation fires before every model call within a turn; gate turn-level reminders on invocationNum == 0.
        if int(payload.get("invocationNum") or 0) != 0:
            return {}
        text = guards.user_prompt_submit(norm, config)
        return _inject_system_message(text) if text else {}

    if event == "Stop":
        reason = guards.stop(norm, config)
        if reason:
            return {"decision": "continue", "reason": reason}
        return {"decision": "allow"}

    return {}


def main() -> int:
    raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    try:
        payload = json.loads(raw or "{}")
        if not isinstance(payload, dict):
            payload = {}
        project = Path(_default_cwd(payload))
        result = answer(payload, load_config(project))
    except Exception as error:  # the dispatcher broke: fail open and say why on stderr
        sys.stderr.write(f"gdstudio antigravity hooks: {type(error).__name__}: {error} (call allowed)\n")
        sys.stdout.write("{}")
        return 0
    sys.stdout.write(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
