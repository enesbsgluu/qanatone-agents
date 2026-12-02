"""Generated files match the cards, are deterministic, and are valid for their runtime."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml

from qanatone_agents import render
from qanatone_agents.cards import load

ROOT = Path(__file__).resolve().parents[1]
CLAUDE_TOOLS = {"Read", "Grep", "Glob", "WebFetch", "WebSearch", "Write", "Edit"}


def frontmatter(text: str) -> dict:
    assert text.startswith("---\n")
    head, _ = text[4:].split("\n---\n", 1)
    return yaml.safe_load(head)


def test_committed_files_are_up_to_date():
    assert render.drift(load(ROOT)) == [], "run `qanatone-agents render` and commit generated/"


def test_rendering_is_deterministic():
    h = load(ROOT)
    assert render.render_all(h) == render.render_all(load(ROOT))


@pytest.mark.parametrize("card", load(ROOT).cards, ids=lambda c: c.id)
def test_claude_code_subagent_file(card):
    h = load(ROOT)
    text = render.render_all(h)[Path("generated/claude/agents") / f"{card.id}.md"]
    fm = frontmatter(text)
    assert fm["name"] == card.id
    assert fm["model"] in {"haiku", "sonnet", "opus"}
    assert len(fm["description"]) <= 1024 and "Use when:" in fm["description"]
    if "tools" in fm:
        assert set(t.strip() for t in fm["tools"].split(",")) <= CLAUDE_TOOLS
    for action, level in card.data["authority"]["actions"].items():
        assert f"| `{action}` | {level} |" in text
    for never in card.data["authority"]["never"]:
        assert " ".join(never.split()) in text


def test_agents_md_lists_every_agent_and_level_c_action():
    h = load(ROOT)
    text = render.render_all(h)[Path("generated/AGENTS.md")]
    for c in h.cards:
        assert f"(claude/agents/{c.id}.md)" in text
        for action, level in c.data["authority"]["actions"].items():
            if level == "C":
                assert f"`{action}`" in text


def test_drift_detects_stale_missing_and_extra(tmp_path):
    for name in ("holding.yaml", "never_map.yaml", "schema", "agents", "generated"):
        src = ROOT / name
        (shutil.copytree if src.is_dir() else shutil.copy)(src, tmp_path / name)
    h = load(tmp_path)
    assert render.drift(h) == []
    (tmp_path / "generated/claude/agents/booking.md").write_text("edited by hand\n", encoding="utf-8")
    (tmp_path / "generated/claude/agents/greeter.md").unlink()
    (tmp_path / "generated/claude/agents/ghost.md").write_text("x\n", encoding="utf-8")
    assert set(render.drift(h)) == {
        "missing generated/claude/agents/greeter.md",
        "stale generated/claude/agents/booking.md",
        "extra generated/claude/agents/ghost.md",
    }
    render.write(h)
    assert render.drift(h) == []


def test_holding_gate_file_matches_every_card():
    import re
    h = load(ROOT)
    doc = yaml.safe_load(render.render_all(h)[Path("generated/holding/authority.yaml")])
    assert set(doc["agents"]) == {c.id for c in h.cards}
    patterns = [re.compile(p) for p in doc["level_c_actions"]]
    for c in h.cards:
        a = doc["agents"][c.id]
        assert a["actions"] == c.data["authority"]["actions"]          # same actions, same levels
        assert a["kill_switch_owner"] in h.humans
        for action, level in a["actions"].items():
            if any(p.search(action) for p in patterns):
                assert level == "C", f"{c.id}.{action}"


def test_runtime_file_resolves_every_never_item():
    h = load(ROOT)
    doc = yaml.safe_load(render.render_all(h)[Path("generated/holding/runtime.yaml")])
    assert doc["format"] == "agent-holding-runtime/1" and len(doc["agents"]) == 39
    ids = set(doc["check_ids"]["built"]) | set(doc["check_ids"]["planned"])
    for aid, a in doc["agents"].items():
        assert a["never"], aid
        for item in a["never"]:
            assert {"absent", "only_c", "checks", "review"} & set(item), f"{aid}: {item['text']}"
            assert set(item.get("checks", [])) <= ids, f"{aid}: {item['text']}"
        assert a["output"]["format"] and a["model_tier"] and a["kill_switch_owner"] in doc["humans"]
