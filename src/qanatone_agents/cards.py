"""Load the holding rules and the agent cards from a repository checkout."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Card:
    path: Path
    data: dict

    @property
    def id(self) -> str:
        return self.data.get("id", "")

    @property
    def department(self) -> str:
        return self.data.get("department", "")


@dataclass(frozen=True)
class Holding:
    root: Path
    rules: dict
    schema: dict
    cards: list[Card]
    never_map: dict = None  # never_map.yaml: how each `never` sentence is enforced (lint L013)

    @property
    def humans(self) -> dict:
        return self.rules.get("humans", {})

    def card(self, card_id: str) -> Card | None:
        return next((c for c in self.cards if c.id == card_id), None)


def _read_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a mapping at the top level")
    return data


def load(root: Path | str = ".") -> Holding:
    root = Path(root)
    rules = _read_yaml(root / "holding.yaml")
    schema = json.loads((root / "schema" / "agent-card.schema.json").read_text(encoding="utf-8"))
    cards = [Card(p, _read_yaml(p)) for p in sorted((root / "agents").glob("*/*.yaml"))]
    nm_path = root / "never_map.yaml"
    never_map = _read_yaml(nm_path) if nm_path.exists() else {}
    return Holding(root=root, rules=rules, schema=schema, cards=cards, never_map=never_map)
