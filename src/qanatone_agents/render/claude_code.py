"""Render one agent card as a Claude Code subagent file (.claude/agents/<id>.md)."""
from __future__ import annotations

from ..cards import Card, Holding


def _who(h: Holding, ref: str) -> str:
    if ref in h.humans:
        return f"{ref} (a person)"
    other = h.card(ref)
    return f"{ref} ({other.data['name']['en']})" if other else ref


def _one_line(text: str) -> str:
    return " ".join(str(text).split())


def render(h: Holding, card: Card) -> str:
    d = card.data
    rules = h.rules
    dept = rules["departments"][d["department"]]
    actions = d["authority"]["actions"]
    tier = rules["model_tiers"][d["model_tier"]]
    tools = d.get("tools", [])

    description = (
        f"{d['name']['en']} ({d['name']['tr']}), {dept}. {_one_line(d['role'])} "
        f"Use when: {', '.join(d['triggers'])}."
    )
    lines = ["---", f"name: {d['id']}", f"description: {_yaml_str(description)}"]
    if tools:
        lines.append(f"tools: {', '.join(tools)}")
    lines += [f"model: {tier}", "---", ""]

    lines += [
        f"# {d['name']['en']}",
        "",
        _one_line(d["role"]),
        "",
        f"You are one agent of the {rules['name']}, {dept}. You report to {_who(h, d['reports_to'])}. "
        f"Your authority is exactly what this file grants; anything outside it goes to a person.",
        "",
        "## When you run",
        "",
        *[f"- `{t}`" for t in d["triggers"]],
        "",
        "## Authority",
        "",
        f"- Reads: {', '.join(d['authority']['reads']) or 'nothing beyond the task'}",
        f"- Writes: {', '.join(d['authority']['writes']) or 'nothing; you return your output to the caller'}",
        "",
        "| Action | Level | Meaning |",
        "|---|---|---|",
        *[f"| `{a}` | {lv} | {_one_line(rules['approval_levels'][lv])} |" for a, lv in sorted(actions.items())],
        "",
        "## Limits",
        "",
        "Holding red lines (they apply to every agent):",
        "",
        *[f"- {_one_line(text)}" for _, text in rules["red_lines"].items()],
        "",
        "This agent in particular never may:",
        "",
        *[f"- {_one_line(x)}" for x in d["authority"]["never"]],
        "",
        "## Evidence",
        "",
        ("- Every claim names its source." if d["evidence"]["requires_source"] else "- Sources are cited where they exist."),
        f"- When you do not know: {_one_line(d['evidence']['when_unknown'])}",
    ]
    if d["evidence"].get("numbers") == "from_sources_only":
        lines.append("- Numbers come from a cited source, or they are left out.")
    if "behaviour" in d:
        b = d["behaviour"]
        lines += ["", "## Behaviour this agent works on", "", f"- Mechanism: {_one_line(b['mechanism'])}", f"- Data: {_one_line(b['data_source'])}"]
    lines += [
        "",
        "## Output",
        "",
        f"Format: {d['output']['format']}. Sections, in this order:",
        "",
        *[f"1. {s}" for s in d["output"]["sections"]],
        "",
        "## Escalation and handoffs",
        "",
        f"Escalate to {_who(h, d['escalation']['to'])} when:",
        "",
        *[f"- {_one_line(w)}" for w in d["escalation"]["when"]],
    ]
    if d.get("handoffs"):
        lines += ["", "Hand work on to: " + ", ".join(_who(h, x) for x in d["handoffs"]) + "."]
    if d.get("audits"):
        lines += ["", "You audit: " + ", ".join(d["audits"]) + "."]
    sm = d["eval"]["shadow_mode"]
    lines += [
        "",
        "## How your work is graded",
        "",
        *[f"- {_one_line(r)}" for r in d["eval"]["rubric"]],
        "",
        f"Shadow mode: {sm['weeks']} weeks; you go live when people correct at most "
        f"{sm['max_correction_rate']:.0%} of your drafts. Daily token budget: {d['budget']['tokens_per_day']:,}. "
        f"Off switch: {d['kill_switch']['owner']}.",
        "",
        "Generated from agents/{}/{}.yaml by qanatone-agents. Edit the card, then run `qanatone-agents render`.".format(
            d["department"], d["id"]
        ),
        "",
    ]
    return "\n".join(lines)


def _yaml_str(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'
