"""Selbsttests für v0.2.9: Befunde aus Cloud-Testläufen."""
from pathlib import Path

import pytest

from test_storyflow import feature_branch, hook, repo  # noqa: F401  (repo ist eine Fixture)

PLUGIN = Path(__file__).resolve().parents[1]


def read(rel):
    return (PLUGIN / rel).read_text(encoding="utf-8")


def guard(repo, cmd):
    return hook("guard_bash.py", {"tool_input": {"command": cmd}}, repo)


# --- Force-Push-Erkennung nur im eigenen Befehlsteil ---------------------------------------

@pytest.mark.parametrize("cmd", [
    "git push -u origin feature/GO-1-x && gh api repos/o/r/pulls -f title=x -f head=y",
    "git push origin feature/GO-1-x; gh api -X PATCH repos/o/r/issues/1 -f body=x",
    "git push origin feature/GO-1-x | tail -1",
])
def test_push_followed_by_other_command_with_f_flag_allowed(repo, cmd):
    feature_branch(repo)
    assert guard(repo, cmd).returncode == 0


@pytest.mark.parametrize("cmd", [
    "git push -f origin feature/GO-1-x",
    "git push --force origin feature/GO-1-x && echo ok",
    "git push origin +feature/GO-1-x",
    "echo a && git push --force-with-lease origin feature/GO-1-x",
    "git push origin feature/GO-1-x && git push -f origin feature/GO-1-x",
])
def test_force_push_still_blocked(repo, cmd):
    feature_branch(repo)
    r = guard(repo, cmd)
    assert r.returncode == 2
    assert "Force-Push" in r.stderr


def test_second_push_to_protected_branch_in_chain_blocked(repo):
    feature_branch(repo)
    assert guard(repo, "git push origin feature/GO-1-x && git push origin main").returncode == 2


# --- Anleitungen für Cloud-Sitzungen ----------------------------------------------------------

def test_verify_explains_shallow_clone_diff():
    text = read("skills/verify/SKILL.md")
    assert "no merge base" in text and "git diff origin/<base> HEAD" in text


def test_build_explains_venv_in_cloud():
    assert ".venv-local" in read("skills/build/SKILL.md")


def test_plan_template_does_not_pretick_feature_test():
    assert "- [x] Standard-Feature-Test" not in read("templates/plan.md")


def test_ship_explains_branch_delete_fallback():
    assert "Delete branch" in read("skills/ship/SKILL.md")


# --- Nur einzelne User Stories, keine Epics ----------------------------------------------------

def test_require_stops_on_epic_before_anything_else():
    text = read("skills/require/SKILL.md")
    epic_check = text.index("## 0a. Ist es eine einzelne User Story?")
    assert epic_check < text.index("## 0b. Ist die Story frei?") < text.index("## 1. Quellen lesen")
    section = text[epic_check:text.index("## 0b.")]
    assert "Epic" in section and "Child Work Items" in section and "anhalten" in section
    assert "epic-intake" in section


def test_require_asks_when_jira_not_connected():
    section = read("skills/require/SKILL.md").split("## 0a.")[1].split("## 0b.")[0]
    assert "Jira nicht verbunden" in section and "einmal fragen" in section


def test_next_says_only_single_stories():
    assert "nie ein Epic" in read("skills/next/SKILL.md")
