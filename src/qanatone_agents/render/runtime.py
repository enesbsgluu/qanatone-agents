"""Render the cards as the runtime file agent-holding executes (generated/holding/runtime.yaml).

authority.yaml carries only what the approval gate needs. This file carries the whole card as the runtime
uses it: model tier, actions, tools, evidence rules, output contract, eval rubric, shadow mode, budget, the
off switch - and each `never` item resolved through never_map.yaml into what enforces it (absent or C-only
action, check ids, or person review). agent-holding copies it at a recorded commit with its SHA-256.

Deterministic (agents sorted, no timestamps) so the drift check catches a card change that was not rebuilt.
"""
from __future__ import annotations

import yaml

from ..cards import Holding

HEADER = (
    "# Generated from holding.yaml, never_map.yaml and agents/ by qanatone-agents (`qanatone-agents render`);\n"
    "# do not edit. Format: agent-holding runtime (docs/RUNTIME.md). Every never item names its enforcement.\n"
)


def _one_line(text) -> str:
    return " ".join(str(text).split())


def _never(card: dict, entries: dict) -> list[dict]:
    out = []
    for sentence in card["authority"]["never"]:
        e = entries.get(sentence) or {}
        item = {"text": sentence}
        for kind in ("absent", "only_c"):
            if kind in e:
                item[kind] = e[kind]
        if e.get("checks"):
            item["checks"] = list(e["checks"])
            item["scope"] = e.get("scope", "output")
        if e.get("review"):
            item["review"] = _one_line(e["review"])
        out.append(item)
    return out


def render(h: Holding) -> str:
    entries = (h.never_map or {}).get("never") or {}
    agents = {}
    for card in sorted(h.cards, key=lambda c: c.id):
        d = card.data
        ev = d.get("evidence") or {}
        out = d.get("output") or {}
        sm = ((d.get("eval") or {}).get("shadow_mode")) or {}
        agents[card.id] = {
            "name": d.get("name", {}),
            "role": _one_line(d.get("role", "")),
            "department": d.get("department", ""),
            "model_tier": d.get("model_tier", ""),
            "reports_to": d.get("reports_to", ""),
            "escalates_to": (d.get("escalation") or {}).get("to", ""),
            "kill_switch_owner": (d.get("kill_switch") or {}).get("owner", ""),
            "reads": list(d["authority"].get("reads", [])),
            "writes": list(d["authority"].get("writes", [])),
            "actions": {a: lvl for a, lvl in sorted(d["authority"]["actions"].items())},
            "tools": list(d.get("tools", [])),
            "red_lines": list(d.get("red_lines", [])),
            "never": _never(d, entries),
            "evidence": {"requires_source": bool(ev.get("requires_source", False)),
                         "numbers": ev.get("numbers", "none"),
                         "when_unknown": _one_line(ev.get("when_unknown", ""))},
            "output": {"format": out.get("format", ""), "sections": list(out.get("sections", []))},
            "rubric": [_one_line(r) for r in (d.get("eval") or {}).get("rubric", [])],
            "shadow_mode": {"weeks": int(sm.get("weeks", 0)),
                            "max_correction_rate": float(sm.get("max_correction_rate", 0.0))},
            "budget_tokens": int((d.get("budget") or {}).get("tokens_per_day", 0)),
        }
    doc = {
        "source": "qanatone-agents",
        "format": "agent-holding-runtime/1",
        "holding_version": str(h.rules.get("version", "")),
        "never_map_version": str((h.never_map or {}).get("version", "")),
        "level_c_actions": list(h.rules.get("level_c_actions", [])),
        "humans": sorted(h.humans),
        "check_ids": {k: list(v) for k, v in ((h.never_map or {}).get("check_ids") or {}).items()},
        "agents": agents,
    }
    return HEADER + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=1000)
