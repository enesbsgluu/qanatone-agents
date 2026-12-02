# qanatone-agents

**Governance-first agent cards for an AI agent holding.** 39 agents in six departments, each defined by what it may read, write and do on its own, what needs a person, what it must never do, what evidence its claims need, and how its work is graded. A linter checks the holding's rules mechanically. Renderers turn the cards into Claude Code subagent files, an `AGENTS.md`, and an authority file that [agent-holding](https://github.com/enesbsgluu/agent-holding)'s approval gate enforces at runtime.

An agent here is defined by authority, not personality. The card is the contract; the prompt is generated from it.

```
pip install -e ".[dev]"
qanatone-agents lint      # check every card against the holding rules
qanatone-agents render    # write generated/claude/agents/*.md, generated/AGENTS.md, generated/holding/{authority,runtime}.yaml
qanatone-agents check     # CI: lint, then fail if generated files are out of date
qanatone-agents rules     # list the lint rules
```

To use the agents in Claude Code, copy `generated/claude/agents/*.md` into your project's `.claude/agents/`. Tools that read `AGENTS.md` can use `generated/AGENTS.md`.

## Layout

```
holding.yaml                   rules every card inherits: approval levels, red lines, memory tiers,
                               language layer, people, level-C action patterns, model tiers, build order
schema/agent-card.schema.json  JSON Schema (2020-12) for one card
agents/<department>/<id>.yaml  39 cards
generated/                     rendered output (Claude Code subagents, AGENTS.md, holding/authority.yaml and runtime.yaml),
                               committed and checked for drift in CI
src/qanatone_agents/           loader, linter, renderers, CLI
tests/                         one broken-card test per lint rule, render and drift tests
```

## Approval levels

| Level | Meaning |
|---|---|
| A | The agent acts and logs it. |
| B | The agent acts and notifies a person, who can undo it. |
| C | Nothing happens until a person approves. Default for anything that leaves the company. |

## Runtime enforcement

`generated/holding/authority.yaml` carries each agent's actions and levels, whom it reports to, where it escalates, who owns its off switch, and its token budget, in the format of agent-holding's `AuthorityGate`. agent-holding keeps a copy taken at a recorded commit, with its SHA-256, and tests all 72 actions (44 A, 10 B, 18 C) by behaviour:

- a C action does not run until a person approves it, and never runs after a rejection;
- B runs and notifies;
- A runs silently;
- an action that is not on a card is denied;
- first-month mode queues everything.

The gate enforces the levels and default-deny.

`never_map.yaml` says how each `never` sentence is enforced, and `generated/holding/runtime.yaml` carries every card with
that resolution, for agent-holding's general runtime (its `docs/RUNTIME.md`). Three kinds: the card may not carry a
matching action (`absent`; the gate denies anything not on the card), a matching action may exist only at level C
(`only_c`), or a mechanical check in agent-holding runs on the agent's output (`checks`). What code cannot judge is
marked `review` with the reason. Lint rule L013 fails a card whose `never` sentence has no entry, an entry naming an
unknown check, or a card that carries an action its own `never` list rules out.

Coverage on 2026-12-02, over the 116 `never` items on the 39 cards: 86 enforced by code, 7 partly by code and partly
by review, 8 waiting for a planned check (the marketing checks: myths, ad label, sourced scarcity and social proof,
real-person likeness, mechanism ids), 15 left to review (calendar and price-policy lookups, thresholds and ledgers the
runtime does not hold yet, judgements such as "advice versus information" or a vulnerable audience). The figure is
reported, not a target.

## Lint rules

| ID | Rule |
|---|---|
| L001 | Card matches the JSON Schema |
| L002 | `id` equals the file name; `department` equals the folder |
| L003 | Agent ids are unique |
| L004 | `reports_to`, escalation, handoffs and audits name an existing agent or person |
| L005 | The off switch is owned by a person listed in `holding.yaml` |
| L006 | Every red line a card cites is defined in `holding.yaml` |
| L007 | Actions that commit the company or act outside it (send, confirm, post, launch, start, propose, merge, raise budget) are level C |
| L008 | Institutional memory is written only through level C proposals |
| L009 | An auditor audits other departments only, never its own or itself |
| L010 | The chain of command has no cycle and ends at a person |
| L011 | File-editing tools go only to agents that write something |
| L012 | An agent never hands off to itself |
| L013 | Every `never` item has an enforcement in `never_map.yaml`; the card carries no action its `never` list rules out; check ids exist |

Each rule has a test that breaks a copy of the real cards in exactly one way and asserts that only that rule fires. When the linter first ran on the 37 hand-written cards it found two real problems: the orchestrator's `event:*` trigger was outside the schema's pattern, and the booking agent could propose meeting times to a customer at level B, although the holding's own red line makes date commitments level C. Both cards were corrected.

## Departments and build order

Board, research and finance, marketing, product and technology, revenue operations, corporate services. The build order starts with the shared backbone (identity, events, memory, audit, approval gate), then one channel end to end, and puts the management agents last because they synthesise work that must already exist. See `holding.yaml`.

## Security

Every push is scanned in CI with [Kalkan](https://github.com/enesbsgluu/kalkan), a static auditor for agent instruction files (hidden instructions, exfiltration, invisible characters, over-broad permissions). A high or critical finding fails the build; results go to the repository's Security tab. The first scan: 48 files, 0 findings.

## Credits

The idea of keeping agent definitions as structured files with one source of truth checked in CI was inspired by [agency-agents](https://github.com/msitarzewski/agency-agents) (MIT). No text or code was taken from it; the cards here were written from QANATONE's own holding design. See NOTICE.

## Licence

[PolyForm Noncommercial 1.0.0](LICENSE). Personal, research and evaluation use is free; commercial use needs a separate licence (info@qanatone.com).
