"""The agent roster: every Claude Code and Antigravity definition's frontmatter loads and stays in sync."""

import re
from pathlib import Path

import pytest
import yaml

KIT = Path(__file__).resolve().parents[2]
AGENTS = KIT / ".claude" / "agents"
ANTIGRAVITY_AGENTS = KIT / ".agents" / "agents"
KEY = re.compile(r"^[a-z][a-z_-]*: \S")
ANTIGRAVITY_MODELS = {"inherit", "flash", "pro"}
ANTIGRAVITY_READONLY_TOOLS = {"read_file", "run_command", "manage_task", "search_web", "send_message"}


@pytest.mark.parametrize("path", sorted(AGENTS.glob("*.md")), ids=lambda p: p.stem)
def test_frontmatter_is_one_key_per_line(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "---", "frontmatter must open the file"
    end = lines.index("---", 1)
    for line in lines[1:end]:
        # A wrapped value (a description broken over lines to fit 120 columns) is invalid YAML.
        assert KEY.match(line), f"{path.name}: not a `key: value` line: {line!r}"
    keys = [line.split(":", 1)[0] for line in lines[1:end]]
    assert {"name", "description"} <= set(keys)
    assert dict(line.split(": ", 1) for line in lines[1:end])["name"] == path.stem


def test_roster_is_not_empty():
    assert len(list(AGENTS.glob("*.md"))) >= 4


def test_antigravity_roster_matches_claude_roster():
    assert sorted(p.stem for p in ANTIGRAVITY_AGENTS.glob("*.md")) == sorted(p.stem for p in AGENTS.glob("*.md"))


@pytest.mark.parametrize("path", sorted(ANTIGRAVITY_AGENTS.glob("*.md")), ids=lambda p: p.stem)
def test_antigravity_agent_frontmatter_is_valid(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "---", "frontmatter must open the file"
    end = lines.index("---", 1)
    meta = yaml.safe_load("\n".join(lines[1:end]))
    assert isinstance(meta, dict)
    assert meta.get("name") == path.stem
    assert isinstance(meta.get("description"), str) and meta["description"].strip()
    assert meta.get("subagent") is True
    assert meta.get("model") in ANTIGRAVITY_MODELS
    if path.stem == "reviewer":
        tools = set(meta.get("tools") or [])
        assert tools and tools <= ANTIGRAVITY_READONLY_TOOLS
        assert not (tools & {"write_file", "edit_file"})
    else:
        assert "tools" not in meta
