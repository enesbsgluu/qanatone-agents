"""Renderers turn agent cards into files that agent runtimes read.

Output is deterministic (sorted, no timestamps) so CI can fail when a card
changed but the generated files were not rebuilt.
"""
from __future__ import annotations

from pathlib import Path

from ..cards import Holding
from . import agents_md, claude_code, holding_gate, runtime

GENERATED = Path("generated")


def render_all(h: Holding) -> dict[Path, str]:
    """Map of repository-relative path -> file content."""
    files: dict[Path, str] = {}
    for card in h.cards:
        files[GENERATED / "claude" / "agents" / f"{card.id}.md"] = claude_code.render(h, card)
    files[GENERATED / "AGENTS.md"] = agents_md.render(h)
    files[GENERATED / "holding" / "authority.yaml"] = holding_gate.render(h)
    files[GENERATED / "holding" / "runtime.yaml"] = runtime.render(h)
    return files


def write(h: Holding) -> list[Path]:
    files = render_all(h)
    out_dir = h.root / GENERATED / "claude" / "agents"
    out_dir.mkdir(parents=True, exist_ok=True)
    expected = {h.root / p for p in files}
    for stale in out_dir.glob("*.md"):
        if stale not in expected:
            stale.unlink()
    for rel, text in files.items():
        target = h.root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    return sorted(files)


def drift(h: Holding) -> list[str]:
    """Generated files that are missing, stale or extra on disk."""
    files = render_all(h)
    problems = []
    for rel, text in sorted(files.items()):
        target = h.root / rel
        if not target.exists():
            problems.append(f"missing {rel.as_posix()}")
        elif target.read_text(encoding="utf-8") != text:
            problems.append(f"stale {rel.as_posix()}")
    out_dir = h.root / GENERATED / "claude" / "agents"
    if out_dir.exists():
        for f in sorted(out_dir.glob("*.md")):
            if f.relative_to(h.root) not in files:
                problems.append(f"extra {f.relative_to(h.root).as_posix()}")
    return problems
