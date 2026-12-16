"""Selbsttests für v0.3.0: Umsetzungsplan (P0/P1) und Abnahmeszenarien S1–S8, soweit skriptbar.

Geprüft werden die Skripte und Hooks. Was nur in Skills steht (z. B. Fragerunden),
prüft test_v030_skills unten als Textregel.
"""
import json
from pathlib import Path

import pytest

from test_storyflow import (bash, feature_branch, full_spec, hook, plan, prepare_for_approval,  # noqa: F401
                            repo, run, sh, stage_code)

PLUGIN = Path(__file__).resolve().parents[1]


def read(rel):
    return (PLUGIN / rel).read_text(encoding="utf-8")


def state(repo, key="GO-1"):
    return json.loads((repo / "specs" / key / "state.json").read_text(encoding="utf-8"))


def edit_spec(repo, old, new, key="GO-1"):
    return hook("guard_write.py", {"tool_input": {"file_path": str(repo / f"specs/{key}/spec.md"),
                                                  "old_string": old, "new_string": new}}, repo).returncode


def human_sets_unlock(repo, value, key="GO-1"):
    """Mensch editiert die Datei direkt (kein Hook)."""
    p = repo / "specs" / key / "spec.md"
    t = p.read_text(encoding="utf-8")
    if "unlock:" in t:
        import re
        t = re.sub(r"^unlock:.*$", f"unlock: {value}", t, flags=re.M)
    else:
        t = t.replace("labels: []\n", f"labels: []\nunlock: {value}\n", 1)
    p.write_text(t, encoding="utf-8")


def approve(repo, what="plan", key="GO-1", by="Franzi"):
    return run("state.py", "approve", key, what, "--by", by, repo=repo)


# --- P0-02 gemeinsame Freigabe / S1 / S2 --------------------------------------------------------

@pytest.mark.parametrize("mode", ["express", "standard"])
def test_p0_02_one_joint_approval_before_build_in_both_modes(repo, mode):
    feature_branch(repo)
    prepare_for_approval(repo, mode)
    stage_code(repo)
    assert bash('git commit -m "GO-1: x"', repo) == 2
    assert approve(repo).returncode == 0
    assert bash('git commit -m "GO-1: x"', repo) == 0
    assert "spec-review" not in [h.get("phase") for h in state(repo)["history"]]


def test_p0_02_can_approve_lists_what_is_missing(repo):
    full_spec(repo)
    run("state.py", "init", "GO-1", "standard", repo=repo)
    r = run("state.py", "can-approve", "GO-1", repo=repo)
    assert r.returncode == 1
    for part in ("Analyse", "plan.md", "Plan-Review"):
        assert part in r.stdout


def test_old_build_approval_name_still_works(repo):
    prepare_for_approval(repo)
    assert approve(repo, "build").returncode == 0
    assert "plan" in state(repo)["approvals"]


# --- P0-03 Spec-Lock / S4 ---------------------------------------------------------------------------

def test_p0_03_approved_spec_and_plan_are_locked_for_claude(repo):
    prepare_for_approval(repo)
    assert edit_spec(repo, "size: S", "size: M") == 0                 # vor der Freigabe erlaubt
    approve(repo)
    assert edit_spec(repo, "size: S", "size: M") == 2
    r = hook("guard_write.py", {"tool_input": {"file_path": str(repo / "specs/GO-1/plan.md"), "content": "x"}}, repo)
    assert r.returncode == 2
    assert bash("sed -i 's/size: S/size: M/' specs/GO-1/spec.md", repo) == 2
    assert bash("echo x >> specs/GO-1/plan.md", repo) == 2
    assert bash("cat specs/GO-1/spec.md", repo) == 0


def test_p0_03_claude_cannot_unlock(repo):
    prepare_for_approval(repo)
    approve(repo)
    assert edit_spec(repo, "labels: []", "labels: []\nunlock: Claude 2026-12-16") == 2
    assert bash("sed -i 's/labels: \\[\\]/labels: []\\nunlock: x/' specs/GO-1/spec.md", repo) == 2
    assert run("state.py", "spec-locked", "GO-1", repo=repo).returncode == 0


def test_p0_03_human_unlock_invalidates_approval_and_requires_new_one(repo):
    feature_branch(repo)
    prepare_for_approval(repo)
    approve(repo)
    human_sets_unlock(repo, "Franzi 2026-12-16")
    assert run("state.py", "spec-locked", "GO-1", repo=repo).returncode == 1
    assert edit_spec(repo, "size: S", "size: M") == 0                 # jetzt änderbar
    stage_code(repo)
    assert bash('git commit -m "GO-1: x"', repo) == 2                 # Freigabe ungültig
    assert approve(repo).returncode == 0                              # neue gemeinsame Freigabe
    assert run("state.py", "spec-locked", "GO-1", repo=repo).returncode == 0
    assert bash('git commit -m "GO-1: x"', repo) == 0
    # Claude darf die vorhandene unlock-Zeile beim Schreiben der ganzen Datei unverändert lassen
    human_sets_unlock(repo, "Franzi 2026-12-17")                      # zweiter Unlock
    text = (repo / "specs/GO-1/spec.md").read_text(encoding="utf-8")
    r = hook("guard_write.py", {"tool_input": {"file_path": str(repo / "specs/GO-1/spec.md"),
                                               "content": text.replace("size: S", "size: M")}}, repo)
    assert r.returncode == 0


# --- P0-01 DoR / S3 --------------------------------------------------------------------------------

def test_p0_01_open_blocker_questions_prevent_approval(repo):
    prepare_for_approval(repo)
    p = repo / "specs/GO-1/spec.md"
    p.write_text(p.read_text(encoding="utf-8") + "\n## Offene Punkte\n- [blocker] Welche Rolle darf löschen?\n- [info] Farbe egal\n",
                 encoding="utf-8")
    r = approve(repo)
    assert r.returncode == 2 and "Blocker" in r.stderr
    p.write_text(p.read_text(encoding="utf-8").replace("[blocker] Welche", "[geklärt] [blocker] Welche"), encoding="utf-8")
    assert approve(repo).returncode == 0


# --- P1-01 Risk-Router -----------------------------------------------------------------------------

def test_p1_01_large_story_is_split_not_built(repo):
    prepare_for_approval(repo)
    p = repo / "specs/GO-1/spec.md"
    p.write_text(p.read_text(encoding="utf-8").replace("size: S", "size: L"), encoding="utf-8")
    r = run("risk.py", "GO-1", repo=repo)
    assert r.returncode == 3 and json.loads(r.stdout)["mode"] == "split"
    assert approve(repo).returncode == 2


def test_p1_01_risk_feature_ticked_by_claude_routes_standard(repo):
    full_spec(repo, body="## Risikomerkmale\n- [x] Authentifizierung oder Rechte: neue Rolle\n- [ ] Neue externe Schnittstelle\n")
    assert json.loads(run("risk.py", "GO-1", repo=repo).stdout)["mode"] == "standard"
    full_spec(repo, body="## Risikomerkmale\n- [ ] Authentifizierung oder Rechte\n")
    assert json.loads(run("risk.py", "GO-1", repo=repo).stdout)["mode"] == "express"


# --- P0-08 Refactoring / S5 -------------------------------------------------------------------------

def test_p0_08_announced_refactoring_needs_separate_approval(repo):
    feature_branch(repo)
    prepare_for_approval(repo)
    plan(repo, refactoring="- parser.py: Duplikat mit service.py zusammenführen (betrifft AC-OLD-03)")
    approve(repo)
    stage_code(repo)
    r = run("state.py", "can-build", "GO-1", repo=repo)
    assert r.returncode == 1 and "Refactoring" in r.stdout
    assert bash('git commit -m "GO-1: x"', repo) == 2
    approve(repo, "refactoring")
    assert bash('git commit -m "GO-1: x"', repo) == 0


# --- P0-09 Fix-Grenzen / S7 --------------------------------------------------------------------------

def fix(repo, cause):
    return run("state.py", "fix-attempt", "GO-1", "--cause", cause, repo=repo).returncode


def test_p0_09_three_attempts_per_cause(repo):
    run("state.py", "init", "GO-1", "express", repo=repo)
    assert [fix(repo, "R1") for _ in range(4)] == [0, 0, 0, 3]
    assert state(repo)["phase"] == "blocked"


def test_p0_09_sixth_cause_stops(repo):
    run("state.py", "init", "GO-1", "express", repo=repo)
    assert [fix(repo, f"R{i}") for i in range(1, 7)] == [0, 0, 0, 0, 0, 3]


def test_p0_09_resolved_cause_keeps_counting_if_it_comes_back(repo):
    run("state.py", "init", "GO-1", "express", repo=repo)
    fix(repo, "R1"); fix(repo, "R1")
    run("state.py", "fix-resolved", "GO-1", "--cause", "R1", repo=repo)
    assert fix(repo, "R1") == 0 and fix(repo, "R1") == 3


# --- P0-07 / P1-06 Reviews ----------------------------------------------------------------------------

def review(repo, *args):
    return run("review.py", *args, repo=repo)


def test_p0_07_both_reviews_required_in_both_modes(repo):
    run("state.py", "init", "GO-1", "express", repo=repo)
    r = review(repo, "check", "GO-1")
    assert r.returncode == 1 and "Test-Review fehlt" in r.stdout and "Code-Review fehlt" in r.stdout
    review(repo, "complete", "GO-1", "test")
    assert review(repo, "check", "GO-1").returncode == 1
    review(repo, "complete", "GO-1", "code")
    assert review(repo, "check", "GO-1").returncode == 0


def test_p0_07_critical_blocks_and_cannot_be_accepted(repo):
    review(repo, "complete", "GO-1", "test"); review(repo, "complete", "GO-1", "code")
    review(repo, "add", "GO-1", "code", "kritisch", "app.py:1", "Inhalt im Log")
    assert review(repo, "check", "GO-1").returncode == 1
    assert review(repo, "accept", "GO-1", "R1", "--by", "Franzi", "--reason", "egal").returncode == 2
    review(repo, "resolve", "GO-1", "R1", "--by", "fixer", "--reason", "behoben")
    assert review(repo, "check", "GO-1").returncode == 0


def test_p0_07_high_needs_reason_and_never_for_security(repo):
    review(repo, "complete", "GO-1", "test"); review(repo, "complete", "GO-1", "code")
    review(repo, "add", "GO-1", "code", "hoch", "app.py:2", "Lock fehlt")
    review(repo, "add", "GO-1", "code", "hoch", "app.py:3", "Key im Log", "--category", "security")
    assert review(repo, "check", "GO-1").returncode == 1
    assert review(repo, "accept", "GO-1", "R1", "--by", "Franzi", "--reason", " ").returncode == 2
    assert review(repo, "accept", "GO-1", "R1", "--by", "Franzi", "--reason", "UI speichert noch nicht").returncode == 0
    assert review(repo, "accept", "GO-1", "R2", "--by", "Franzi", "--reason", "x").returncode == 2
    assert review(repo, "check", "GO-1").returncode == 1
    review(repo, "resolve", "GO-1", "R2", "--by", "fixer", "--reason", "Key entfernt")
    assert review(repo, "check", "GO-1").returncode == 0


def test_p1_06_only_affected_review_goes_stale_after_fix(repo):
    feature_branch(repo)
    review(repo, "complete", "GO-1", "test"); review(repo, "complete", "GO-1", "code")
    (repo / "tests").mkdir()
    (repo / "tests/test_x.py").write_text("def test_ac_x_01(): pass\n", encoding="utf-8")
    sh(["git", "add", "-A"], repo); sh(["git", "commit", "-qm", "GO-1: fix Test"], repo)
    r = review(repo, "check", "GO-1")
    assert "Test-Review veraltet" in r.stdout and "Code-Review veraltet" not in r.stdout
    review(repo, "complete", "GO-1", "test")
    (repo / "app.py").write_text("x = 3\n", encoding="utf-8")
    sh(["git", "add", "-A"], repo); sh(["git", "commit", "-qm", "GO-1: fix Code"], repo)
    r = review(repo, "check", "GO-1")
    assert "Code-Review veraltet" in r.stdout and "Test-Review veraltet" not in r.stdout


def test_reviews_file_only_via_script(repo):
    r = hook("guard_write.py", {"tool_input": {"file_path": str(repo / "specs/GO-1/reviews.json"), "content": "{}"}}, repo)
    assert r.returncode == 2
    assert bash("echo '{}' > specs/GO-1/reviews.json", repo) == 2


# --- P0-05 / P0-06 Gate / S6 ----------------------------------------------------------------------------

def gate_cfg(repo, tests_cmd, extra=""):
    with (repo / "storyflow.toml").open("a", encoding="utf-8") as fh:
        fh.write(f"[tests]\ncommand = {json.dumps(tests_cmd)}\ntest_name_must_contain_ac_id = false\n{extra}")


def gate(repo):
    r = run("gate.py", "GO-1", repo=repo)
    ev = json.loads((repo / "specs/GO-1/evidence.json").read_text(encoding="utf-8"))
    return r, {x["check"]: x for x in ev["results"]}, ev


def test_p0_06_three_states_and_required_lint_blocks(repo):
    gate_cfg(repo, "echo '3 passed'", '[gate]\nrequired = ["tests", "lint"]\noptional = ["feature-test"]\n')
    r, res, ev = gate(repo)
    assert res["lint"]["status"] == "NOT_CONFIGURED" and res["lint"]["required"]
    assert res["feature-test"]["status"] == "NOT_CONFIGURED" and not res["feature-test"]["required"]
    assert "lint" in ev["blocking"] and "feature-test" not in ev["blocking"]
    assert r.returncode == 1 and "NOT_CONFIGURED" in r.stdout


def test_p0_06_optional_lint_not_configured_does_not_block_but_failing_does(repo):
    gate_cfg(repo, "echo '3 passed'", '[gate]\nrequired = ["tests"]\noptional = ["lint"]\n')
    _, res, ev = gate(repo)
    assert res["lint"]["status"] == "NOT_CONFIGURED" and "lint" not in ev["blocking"]
    with (repo / "storyflow.toml").open("a", encoding="utf-8") as fh:
        fh.write('')
    t = (repo / "storyflow.toml").read_text(encoding="utf-8").replace("[tests]\n", "[tests]\nlint_command = \"false\"\n")
    (repo / "storyflow.toml").write_text(t, encoding="utf-8")
    _, res, ev = gate(repo)
    assert res["lint"]["status"] == "FAIL" and "lint" in ev["blocking"]


@pytest.mark.parametrize("out,reason", [
    ("no tests ran in 0.01s", "Keine Tests"),
    ("collected 0 items", "Keine Tests"),
    ("5 passed, 2 skipped in 1s", "übersprungen"),
])
def test_p0_05_zero_tests_or_skips_fail(repo, out, reason):
    gate_cfg(repo, f"echo '{out}'", '[gate]\nrequired = ["tests"]\noptional = []\n')
    _, res, ev = gate(repo)
    assert res["tests"]["status"] == "FAIL" and reason in res["tests"]["summary"]


def test_p0_05_xfail_is_not_a_skip_and_allowed_skips_configurable(repo):
    gate_cfg(repo, "echo '354 passed, 1 xfailed in 12s'", 'allowed_skips = 1\n[gate]\nrequired = ["tests"]\noptional = []\n')
    _, res, _ = gate(repo)
    assert res["tests"]["status"] == "PASS" and "354 passed" in res["tests"]["summary"]


def test_p0_05_missing_test_command_blocks(repo):
    gate_cfg(repo, "", '[gate]\nrequired = ["tests"]\noptional = []\n')
    r, res, _ = gate(repo)
    assert res["tests"]["status"] == "NOT_CONFIGURED" and r.returncode == 1


def test_p1_04_output_is_compact_and_log_only_on_failure(repo):
    gate_cfg(repo, "python3 -c \"print('x'*5000); print('3 passed')\"", '[gate]\nrequired = ["tests"]\noptional = []\n')
    r, res, _ = gate(repo)
    assert "tail" not in res["tests"] and len(r.stdout) < 2000
    assert "tail" in res["secret-scan"] or res["secret-scan"]["status"] == "PASS"


def test_p0_10_gate_fresh_only_on_current_code(repo):
    feature_branch(repo)
    gate_cfg(repo, "echo '3 passed'", '[gate]\nrequired = ["tests"]\noptional = []\n')
    prepare_for_approval(repo)
    approve(repo)
    sh(["git", "add", "-A"], repo); sh(["git", "commit", "-qm", "GO-1: Spec und Plan"], repo)
    review(repo, "complete", "GO-1", "test"); review(repo, "complete", "GO-1", "code")
    r, _, ev = gate(repo)
    assert ev["passed"], r.stdout
    assert run("gate.py", "fresh", "GO-1", repo=repo).returncode == 0
    sh(["git", "add", "specs"], repo); sh(["git", "commit", "-qm", "GO-1: Zustand"], repo)
    assert run("gate.py", "fresh", "GO-1", repo=repo).returncode == 0      # nur specs/ geändert
    (repo / "app.py").write_text("x = 9\n", encoding="utf-8")
    assert run("gate.py", "fresh", "GO-1", repo=repo).returncode == 1


# --- P0-10 / S8: kein Merge durch Claude -------------------------------------------------------------------

@pytest.mark.parametrize("cmd", [
    "gh pr merge 14 --squash",
    "gh api -X PUT repos/o/r/pulls/14/merge",
])
def test_p0_10_claude_never_merges(repo, cmd):
    feature_branch(repo)
    assert bash(cmd, repo) == 2


def test_p0_10_ready_for_review_allowed(repo):
    feature_branch(repo)
    assert bash("gh pr ready 14", repo) == 0


# --- Skills und Vorlagen (Textregeln) ----------------------------------------------------------------------

def test_skills_describe_new_flow():
    nxt = read("skills/next/SKILL.md")
    assert "gemeinsame Freigabe" in nxt and "spec-review" not in nxt.split("## Ablauf")[1].split("## Regeln")[0]
    req = read("skills/require/SKILL.md")
    assert "höchstens 5" in req.lower() and "Runde" in req and "[blocker]" in req
    assert "Technische Annahmen" in read("templates/spec.md") and "Risikomerkmale" in read("templates/spec.md")
    assert "## Refactoring" in read("templates/plan.md")
    ver = read("skills/verify/SKILL.md")
    assert "review.py" in ver and "Code-Review" in ver and "beide Modi" in ver.lower() or "beiden Modi" in ver
    assert "--cause" in read("skills/fix/SKILL.md")
    assert "gate.py\" fresh" in read("skills/ship/SKILL.md") or "gate.py fresh" in read("skills/ship/SKILL.md")


def test_agents_use_one_severity_scale_and_check_maintainability():
    for a in ("code-reviewer", "test-reviewer", "plan-reviewer", "analyst"):
        text = read(f"agents/{a}.md")
        assert "kritisch | hoch | niedrig" in text, a
        assert "blocker | major | minor" not in text, a
    for a in ("code-reviewer", "analyst"):
        assert "Wartbarkeit" in read(f"agents/{a}.md")
