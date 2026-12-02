"""qanatone-agents lint | render | check"""
from __future__ import annotations

import argparse
import sys

from . import render as render_mod
from .cards import load
from .lint import RULES, lint


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="qanatone-agents")
    p.add_argument("--root", default=".", help="repository root (default: current directory)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("lint", help="check every card against the holding rules")
    sub.add_parser("render", help="write generated/claude/agents/*.md, generated/AGENTS.md and generated/holding/{authority,runtime}.yaml")
    sub.add_parser("check", help="lint, then fail if generated files are out of date (CI)")
    sub.add_parser("rules", help="list lint rules")
    args = p.parse_args(argv)

    if args.cmd == "rules":
        for rid, text in RULES.items():
            print(f"{rid}  {text}")
        return 0

    h = load(args.root)
    findings = lint(h)
    for f in findings:
        print(f)
    if args.cmd == "lint" or findings:
        print(f"{len(h.cards)} cards, {len(findings)} findings", file=sys.stderr)
        return 1 if findings else 0

    if args.cmd == "render":
        written = render_mod.write(h)
        print(f"{len(written)} files written under generated/", file=sys.stderr)
        return 0

    problems = render_mod.drift(h)
    for prob in problems:
        print(prob)
    print(f"{len(h.cards)} cards, 0 findings, {len(problems)} generated files out of date", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
