"""Card linter: the holding's rules checked mechanically, card by card and across cards.

Each rule has a stable id so CI output, tests and the README can refer to it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from jsonschema import Draft202012Validator

from .cards import Card, Holding

RULES = {
    "L001": "Card matches schema/agent-card.schema.json",
    "L002": "id equals the file name; department equals the folder",
    "L003": "Agent ids are unique",
    "L004": "reports_to, escalation, handoffs and audits name an existing agent or person",
    "L005": "The off switch is owned by a person listed in holding.yaml",
    "L006": "Every red line a card cites is defined in holding.yaml",
    "L007": "Actions that commit the company or act outside it are level C (commitments-are-c)",
    "L008": "Institutional memory is written only through level C proposals (no-solo-institutional-memory)",
    "L009": "An auditor audits other departments only, never its own or itself",
    "L010": "The chain of command has no cycle and ends at a person",
    "L011": "File-editing tools are granted only to agents that write something",
    "L012": "An agent never hands off to itself",
    "L013": "Every never item is enforced by never_map.yaml: absent or C-only actions hold on the card, check ids exist",
}

_MAP_KINDS = ("absent", "only_c", "checks", "review")

_EDIT_TOOLS = {"Write", "Edit"}


@dataclass(frozen=True, order=True)
class Finding:
    rule: str
    card: str
    message: str

    def __str__(self) -> str:
        return f"{self.rule} {self.card}: {self.message}"


def lint(h: Holding) -> list[Finding]:
    out: list[Finding] = []
    validator = Draft202012Validator(h.schema)
    valid: list[Card] = []
    for c in h.cards:
        name = c.path.stem
        errors = sorted(validator.iter_errors(c.data), key=lambda e: list(e.path))
        for e in errors:
            where = "/".join(str(p) for p in e.path) or "(card)"
            out.append(Finding("L001", name, f"{where}: {e.message}"))
        if not errors:
            valid.append(c)
        if c.id != name:
            out.append(Finding("L002", name, f"id '{c.id}' differs from file name '{name}'"))
        if c.department != c.path.parent.name:
            out.append(Finding("L002", name, f"department '{c.department}' differs from folder '{c.path.parent.name}'"))

    seen: dict[str, Card] = {}
    for c in h.cards:
        if c.id in seen:
            out.append(Finding("L003", c.id, f"also defined in {seen[c.id].path.as_posix()}"))
        seen[c.id] = c

    humans = set(h.humans)
    known = set(seen) | humans
    red_lines = set(h.rules.get("red_lines", {}))
    c_patterns = [re.compile(p) for p in h.rules.get("level_c_actions", [])]

    for c in valid:
        d = c.data
        refs = [("reports_to", d["reports_to"]), ("escalation.to", d["escalation"]["to"])]
        refs += [("handoffs", x) for x in d.get("handoffs", [])]
        refs += [("audits", x) for x in d.get("audits", [])]
        for field, target in refs:
            if target not in known:
                out.append(Finding("L004", c.id, f"{field} names unknown '{target}'"))

        if d["kill_switch"]["owner"] not in humans:
            out.append(Finding("L005", c.id, f"kill_switch.owner '{d['kill_switch']['owner']}' is not a person in holding.yaml"))

        for rl in d.get("red_lines", []):
            if rl not in red_lines:
                out.append(Finding("L006", c.id, f"red line '{rl}' is not defined in holding.yaml"))

        for action, level in d["authority"]["actions"].items():
            if level != "C" and any(p.search(action) for p in c_patterns):
                out.append(Finding("L007", c.id, f"action '{action}' is level {level}; it must be C"))

        for w in d["authority"]["writes"]:
            if w == "institutional_memory" or w.startswith("institutional_memory."):
                out.append(Finding("L008", c.id, f"writes '{w}' directly; write proposals and let a person approve"))
        for action, level in d["authority"]["actions"].items():
            if "memory" in action and level != "C":
                out.append(Finding("L008", c.id, f"memory action '{action}' is level {level}; it must be C"))

        for target in d.get("audits", []):
            if target == c.id:
                out.append(Finding("L009", c.id, "audits itself"))
            else:
                other = seen.get(target)
                if other is not None and other.department == c.department:
                    out.append(Finding("L009", c.id, f"audits '{target}' of its own department '{c.department}'"))

        if set(d.get("tools", [])) & _EDIT_TOOLS and not d["authority"]["writes"]:
            out.append(Finding("L011", c.id, "has Write/Edit tools but authority.writes is empty"))

        if c.id in d.get("handoffs", []):
            out.append(Finding("L012", c.id, "hands off to itself"))

    out += _never_enforcement(h, valid)

    for c in valid:
        path = [c.id]
        cur = c
        while True:
            boss = cur.data["reports_to"]
            if boss in humans:
                break
            if boss in path:
                out.append(Finding("L010", c.id, "chain of command loops: " + " -> ".join(path + [boss])))
                break
            nxt = seen.get(boss)
            if nxt is None or nxt not in valid:
                break  # unknown target is already reported by L004
            path.append(boss)
            cur = nxt

    return sorted(set(out))


def _never_enforcement(h: Holding, valid: list[Card]) -> list[Finding]:
    """L013: the runtime enforces `never` items through never_map.yaml; a sentence it cannot find is unenforced."""
    out: list[Finding] = []
    m = h.never_map or {}
    entries = m.get("never") or {}
    ids = set((m.get("check_ids") or {}).get("built", [])) | set((m.get("check_ids") or {}).get("planned", []))
    patterns: dict[str, dict[str, re.Pattern | None]] = {}
    for sentence, e in entries.items():
        e = e or {}
        if not any(k in e for k in _MAP_KINDS):
            out.append(Finding("L013", "never_map", f"'{sentence}' has none of {', '.join(_MAP_KINDS)}"))
        if e.get("scope", "output") not in ("output", "subject") or ("scope" in e and not e.get("checks")):
            out.append(Finding("L013", "never_map", f"'{sentence}' scope: must be output or subject, with checks"))
        for cid in e.get("checks", []):
            if cid not in ids:
                out.append(Finding("L013", "never_map", f"'{sentence}' names unknown check '{cid}'"))
        patterns[sentence] = {}
        for kind in ("absent", "only_c"):
            if kind in e:
                try:
                    patterns[sentence][kind] = re.compile(e[kind])
                except re.error as err:
                    out.append(Finding("L013", "never_map", f"'{sentence}' {kind} regex: {err}"))
    for c in valid:
        actions = c.data["authority"]["actions"]
        for sentence in c.data["authority"]["never"]:
            if sentence not in entries:
                out.append(Finding("L013", c.id, f"never '{sentence}' has no entry in never_map.yaml"))
                continue
            pats = patterns.get(sentence, {})
            if pats.get("absent"):
                for a in actions:
                    if pats["absent"].search(a):
                        out.append(Finding("L013", c.id, f"never '{sentence}' but action '{a}' is on the card"))
            if pats.get("only_c"):
                for a, lvl in actions.items():
                    if pats["only_c"].search(a) and lvl != "C":
                        out.append(Finding("L013", c.id, f"never '{sentence}' but action '{a}' is level {lvl}, not C"))
    return out
