"""Render the cards as an authority file that agent-holding's approval gate loads.

agent-holding's `AuthorityGate.from_yaml` reads `agents.<id>.actions.<action>: A|B|C`
and decides every request from it: A runs, B runs and notifies a person, C waits
in the approval queue, and an action that is not on the card is denied. This file
carries exactly that, plus the facts a runtime needs to route and log decisions:
who the agent reports to, where it escalates, who owns its off switch, and its
token budget.

What it does not carry, because a gate cannot enforce it: the `never` lists (free
text, not action names), evidence rules, output shape, eval rubrics and shadow mode.

Output is deterministic (agents sorted by id, no timestamps or commit ids), so the
drift check fails when a card changes and this file was not rebuilt.
"""
from __future__ import annotations

import yaml

from ..cards import Holding

HEADER = (
    "# Generated from holding.yaml and agents/ by qanatone-agents (`qanatone-agents render`); do not edit.\n"
    "# Format: agent-holding AuthorityGate (agents.<id>.actions.<action>: A|B|C).\n"
    "# Enforced by the gate: approval levels and default-deny. Not carried: never-lists, evidence rules,\n"
    "# eval rubrics, shadow mode.\n"
)


def _one_line(text) -> str:
    return " ".join(str(text).split())


def render(h: Holding) -> str:
    agents = {}
    for card in sorted(h.cards, key=lambda c: c.id):
        d = card.data
        agents[card.id] = {
            "role": _one_line(d.get("role", "")),
            "department": d.get("department", ""),
            "reports_to": d.get("reports_to", ""),
            "escalates_to": (d.get("escalation") or {}).get("to", ""),
            "kill_switch_owner": (d.get("kill_switch") or {}).get("owner", ""),
            "actions": {a: lvl for a, lvl in sorted((d.get("authority") or {}).get("actions", {}).items())},
            "budget_tokens": int((d.get("budget") or {}).get("tokens_per_day", 0)),
        }
    doc = {
        "source": "qanatone-agents",
        "holding_version": str(h.rules.get("version", "")),
        "first_month_mode": False,
        "level_c_actions": list(h.rules.get("level_c_actions", [])),
        "humans": sorted(h.humans),
        "agents": agents,
    }
    return HEADER + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=1000)
