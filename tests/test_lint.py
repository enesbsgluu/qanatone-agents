"""Every lint rule fires on a deliberately broken copy of the real cards, and only that rule."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml

from qanatone_agents.cards import load
from qanatone_agents.lint import RULES, lint

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    for name in ("holding.yaml", "never_map.yaml", "schema", "agents"):
        src = ROOT / name
        (shutil.copytree if src.is_dir() else shutil.copy)(src, tmp_path / name)
    return tmp_path


def edit(repo: Path, rel: str, fn) -> None:
    path = repo / "agents" / rel
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def rules_fired(repo: Path) -> set[str]:
    return {f.rule for f in lint(load(repo))}


def test_real_cards_are_clean():
    findings = lint(load(ROOT))
    assert findings == [], "\n".join(map(str, findings))


def test_there_are_39_cards_in_six_departments():
    h = load(ROOT)
    assert len(h.cards) == 39
    assert {c.department for c in h.cards} == set(h.rules["departments"])


def test_l001_schema(repo):
    edit(repo, "revenue_ops/qualifier.yaml", lambda d: d.pop("budget"))
    assert rules_fired(repo) == {"L001"}


def test_l001_unknown_level(repo):
    edit(repo, "revenue_ops/qualifier.yaml", lambda d: d["authority"]["actions"].update(score_contact="D"))
    assert rules_fired(repo) == {"L001"}


def test_l002_id_differs_from_file(repo):
    edit(repo, "revenue_ops/qualifier.yaml", lambda d: d.update(id="qualifier-two"))
    assert "L002" in rules_fired(repo)


def test_l002_wrong_folder(repo):
    edit(repo, "revenue_ops/qualifier.yaml", lambda d: d.update(department="marketing"))
    assert rules_fired(repo) == {"L002"}


def test_l003_duplicate_id(repo):
    shutil.copy(repo / "agents/revenue_ops/qualifier.yaml", repo / "agents/marketing/qualifier.yaml")
    edit(repo, "marketing/qualifier.yaml", lambda d: d.update(department="marketing"))
    assert rules_fired(repo) == {"L003"}


def test_l004_unknown_reference(repo):
    edit(repo, "revenue_ops/qualifier.yaml", lambda d: d["handoffs"].append("ghost"))
    assert rules_fired(repo) == {"L004"}


def test_l005_kill_switch_owned_by_agent(repo):
    edit(repo, "revenue_ops/qualifier.yaml", lambda d: d["kill_switch"].update(owner="orchestrator"))
    assert rules_fired(repo) == {"L005"}


def test_l006_undefined_red_line(repo):
    edit(repo, "revenue_ops/booking.yaml", lambda d: d["red_lines"].append("be-nice"))
    assert rules_fired(repo) == {"L006"}


@pytest.mark.parametrize("action", ["send_reply", "confirm_booking", "post_public_reply", "raise_budget"])
def test_l007_commitment_below_c(repo, action):
    card = {"send_reply": "revenue_ops/greeter.yaml", "confirm_booking": "revenue_ops/booking.yaml",
            "post_public_reply": "revenue_ops/comment-watcher.yaml", "raise_budget": "corporate/budget-guard.yaml"}[action]
    edit(repo, card, lambda d: d["authority"]["actions"].update({action: "B"}))
    fired = rules_fired(repo)
    # L013 may fire too: where a card's never list also says "only with approval" (only_c), two guards catch it
    assert "L007" in fired and fired <= {"L007", "L013"}


def test_l007_lookalike_name_is_not_a_commitment(repo):
    # raise_budget_alarm only warns; the pattern must not catch it
    h = load(repo)
    assert h.card("budget-guard").data["authority"]["actions"]["raise_budget_alarm"] == "A"
    assert rules_fired(repo) == set()


def test_l008_direct_institutional_memory_write(repo):
    edit(repo, "corporate/trainer.yaml", lambda d: d["authority"]["writes"].append("institutional_memory"))
    assert rules_fired(repo) == {"L008"}


def test_l009_auditor_audits_own_department(repo):
    edit(repo, "board/auditor.yaml", lambda d: d["audits"].append("cfo"))
    assert rules_fired(repo) == {"L009"}


def test_l009_auditor_audits_itself(repo):
    edit(repo, "board/auditor.yaml", lambda d: d["audits"].append("auditor"))
    assert "L009" in rules_fired(repo)


def test_l010_chain_of_command_cycle(repo):
    edit(repo, "board/orchestrator.yaml", lambda d: d.update(reports_to="qualifier"))
    assert rules_fired(repo) == {"L010"}


def test_l011_edit_tools_without_writes(repo):
    def grant(d):
        d["authority"]["writes"] = []
        d["tools"] = ["Read", "Write"]
    edit(repo, "revenue_ops/qualifier.yaml", grant)
    assert rules_fired(repo) == {"L011"}


def test_l012_self_handoff(repo):
    edit(repo, "revenue_ops/qualifier.yaml", lambda d: d["handoffs"].append("qualifier"))
    assert rules_fired(repo) == {"L012"}


def test_every_rule_has_a_test():
    tested = {name.split("_")[1].upper() for name in globals() if name.startswith("test_l0")}
    assert tested == set(RULES)


def edit_map(repo: Path, fn) -> None:
    path = repo / "never_map.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def test_l013_never_item_without_enforcement(repo):
    edit(repo, "revenue_ops/qualifier.yaml", lambda d: d["authority"]["never"].append("sell the office chairs"))
    assert rules_fired(repo) == {"L013"}


def test_l013_entry_with_no_kind(repo):
    edit_map(repo, lambda m: m["never"].update({"quote a price": {}}))
    assert rules_fired(repo) == {"L013"}


def test_l013_unknown_check_id(repo):
    edit_map(repo, lambda m: m["never"].update({"quote a price": {"checks": ["phrase.prize"]}}))
    assert rules_fired(repo) == {"L013"}


def test_l013_absent_action_is_on_the_card(repo):
    # brand-guard never rewrites text; giving it a rewrite action must fail
    edit(repo, "marketing/brand-guard.yaml", lambda d: d["authority"]["actions"].update(rewrite_text="A"))
    assert rules_fired(repo) == {"L013"}


def test_l013_only_c_action_below_c(repo):
    edit(repo, "corporate/budget-guard.yaml", lambda d: d["authority"]["actions"].update(raise_budget="B"))
    assert "L013" in rules_fired(repo)


def test_l013_bad_regex(repo):
    edit_map(repo, lambda m: m["never"].update({"publish a page": {"absent": "(unclosed"}}))
    assert rules_fired(repo) == {"L013"}


def test_l013_bad_scope(repo):
    edit_map(repo, lambda m: m["never"].update({"quote a price": {"checks": ["phrase.price"], "scope": "everything"}}))
    assert rules_fired(repo) == {"L013"}
