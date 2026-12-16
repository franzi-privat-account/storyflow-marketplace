"""Selbsttests für v0.2.8: Befunde aus einem Express-Testlauf."""
from pathlib import Path

import pytest

from test_storyflow import feature_branch, hook, repo  # noqa: F401  (repo ist eine Fixture)

PLUGIN = Path(__file__).resolve().parents[1]


def skill(name):
    return (PLUGIN / "skills" / name / "SKILL.md").read_text(encoding="utf-8")


# --- Branch-Wechsel und Commit im selben Befehl -----------------------------------------

@pytest.mark.parametrize("cmd", [
    "git switch -c feature/GO-1-x && git commit -m x",
    "git checkout -b feature/GO-1-x && git push -u origin feature/GO-1-x",
])
def test_switch_and_commit_in_one_command_blocked_with_hint(repo, cmd):
    r = hook("guard_bash.py", {"tool_input": {"command": cmd}}, repo)
    assert r.returncode == 2
    assert "eigenen Befehl" in r.stderr


def test_plain_commit_on_main_has_no_switch_hint(repo):
    r = hook("guard_bash.py", {"tool_input": {"command": "git commit -m x"}}, repo)
    assert r.returncode == 2
    assert "eigenen Befehl" not in r.stderr


def test_switch_alone_allowed_then_commit_allowed(repo):
    assert hook("guard_bash.py", {"tool_input": {"command": "git switch -c feature/GO-1-x"}}, repo).returncode == 0
    feature_branch(repo)
    assert hook("guard_bash.py", {"tool_input": {"command": "git commit -m 'GO-1: Spec'"}}, repo).returncode == 0


def test_skills_say_switch_and_commit_separately():
    assert "getrennte Befehle" in skill("start")
    assert "nie im selben Befehl" in skill("next")
    assert "getrennte Befehle" in skill("require")


# --- Merge gilt als Abschluss -----------------------------------------------------------

def test_ship_treats_merge_as_done_without_commit_on_main():
    text = skill("ship")
    assert "Nach dem Merge" in text
    assert "gilt der Merge durch den Intent Owner als Abnahme" in text
    assert "schreibst `done` **nicht** nach" in text


def test_ship_commits_acceptance_before_merge():
    assert "damit die Abnahme\n   mit dem Merge in den Hauptbranch kommt" in skill("ship")


def test_next_checks_merge_when_resuming_in_ship():
    text = skill("next")
    assert "Steht er auf `ship`" in text
    assert "Gemergt heißt fertig" in text


def test_rest_table_has_merge_check():
    text = (PLUGIN / "templates" / "github-rest.md").read_text(encoding="utf-8")
    assert "PR gemergt?" in text and "merged_by" in text


def test_status_done_default():
    import sys
    sys.path.insert(0, str(PLUGIN / "scripts"))
    from _config import DEFAULTS  # noqa: E402
    assert DEFAULTS["jira"]["status_done"] == "Done"
