"""Render the holding as one AGENTS.md: shared rules plus a roster that points to each agent file."""
from __future__ import annotations

from ..cards import Holding


def _one_line(text: str) -> str:
    return " ".join(str(text).split())


def render(h: Holding) -> str:
    r = h.rules
    lines = [
        f"# {r['name']}",
        "",
        f"Version {r['version']}. Generated from holding.yaml and agents/ by qanatone-agents; edit those, then run "
        "`qanatone-agents render`.",
        "",
        "An agent here is defined by authority. Each agent's file under `claude/agents/` states what it may read, "
        "write and do on its own, what needs a person, and how its work is graded. Read the agent's own file before "
        "acting as that agent.",
        "",
        "## Approval levels",
        "",
        *[f"- **{lv}**: {_one_line(text)}" for lv, text in r["approval_levels"].items()],
        "",
        "## Red lines (every agent)",
        "",
        *[f"- `{key}`: {_one_line(text)}" for key, text in r["red_lines"].items()],
        "",
        "## Memory",
        "",
        *[f"- **{tier}**: {_one_line(text)}" for tier, text in r["memory_tiers"].items()],
        "",
        "## Language",
        "",
        _one_line(r["language_layer"]),
        "",
        "## People",
        "",
        *[f"- `{who}`: {_one_line(text)}" for who, text in r["humans"].items()],
        "",
        "## Roster",
        "",
    ]
    for dept_key, dept_name in r["departments"].items():
        cards = sorted((c for c in h.cards if c.department == dept_key), key=lambda c: (c.data["phase"], c.id))
        if not cards:
            continue
        lines += [f"### {dept_name}", "", "| Agent | Phase | Reports to | Model | Needs a person (C) | File |", "|---|---|---|---|---|---|"]
        for c in cards:
            d = c.data
            c_actions = sorted(a for a, lv in d["authority"]["actions"].items() if lv == "C")
            lines.append(
                f"| {d['name']['en']} | {d['phase']} | {d['reports_to']} | {r['model_tiers'][d['model_tier']]} | "
                f"{', '.join(f'`{a}`' for a in c_actions) or '-'} | [claude/agents/{d['id']}.md](claude/agents/{d['id']}.md) |"
            )
        lines.append("")
    lines += [
        "## Build order",
        "",
        *[f"{phase}. {_one_line(text)}" for phase, text in r["build_phases"].items()],
        "",
    ]
    return "\n".join(lines)
