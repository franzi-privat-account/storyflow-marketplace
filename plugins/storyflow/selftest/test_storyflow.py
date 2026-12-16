"""Selbsttest der Storyflow-Skripte (ohne Claude, Jira oder GitHub).

Aufruf:  python3 -m pytest -q storyflow-marketplace/plugins/storyflow/selftest
Jeder Test legt ein Wegwerf-Repo an. Es werden nur die Skripte geprüft, nicht die Skills.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
PYSH = SCRIPTS / "py.sh"
KEY = "sk-ant-api03-abcdefghijklmnopqrstuvwxyz0123"


def sh(cmd, cwd, env=None, stdin=None):
    return subprocess.run(cmd, cwd=cwd, input=stdin, capture_output=True, text=True,
                          env={**os.environ, **(env or {})})


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "r"
    r.mkdir()
    for c in (["git", "init", "-q", "-b", "main"], ["git", "config", "user.email", "t@t"],
              ["git", "config", "user.name", "t"]):
        sh(c, r)
    (r / "storyflow.toml").write_text(
        '[project]\nkey="GO"\n[guard]\nprotected_paths=["deploy.yaml",".github/workflows/*","CLAUDE.md"]\n'
        '[risk]\nalways_standard_labels=["stage-3"]\n', encoding="utf-8")
    (r / "app.py").write_text("x = 1\n", encoding="utf-8")
    (r / "deploy.yaml").write_text("a: 1\n", encoding="utf-8")
    sh(["git", "add", "-A"], r); sh(["git", "commit", "-qm", "init"], r)
    return r


def hook(script, payload, repo, fail_closed=True):
    cmd = ["bash", str(PYSH)] + (["--fail-closed"] if fail_closed else []) + [str(SCRIPTS / script)]
    return sh(cmd, repo, env={"CLAUDE_PROJECT_DIR": str(repo)}, stdin=json.dumps(payload))


def bash(cmd, repo):
    return hook("guard_bash.py", {"tool_input": {"command": cmd}}, repo).returncode


def write(path, content, repo):
    return hook("guard_write.py", {"tool_input": {"file_path": str(repo / path), "content": content}}, repo).returncode


def feature_branch(repo, name="feature/GO-1-x"):
    sh(["git", "checkout", "-qb", name], repo)


@pytest.mark.parametrize("cmd", [
    "git commit -m x",
    "git push --force origin feature/x",
    "git push origin +main",
    "git push origin HEAD:main",
    "git push origin HEAD:refs/heads/main",
    "git -C . push origin main",
    "git push",                       # nackter Push, solange HEAD auf main steht
])
def test_bash_blocked_on_main(repo, cmd):
    assert bash(cmd, repo) == 2


def test_bash_allowed_on_feature_branch(repo):
    feature_branch(repo)
    assert bash("git push -u origin feature/GO-1-x", repo) == 0
    assert bash("git push origin feature/GO-1-main-fix", repo) == 0
    assert bash("pytest -q", repo) == 0


@pytest.mark.parametrize("cmd", [
    "echo 'x' > deploy.yaml",
    "sed -i 's/a/b/' .github/workflows/x.yml",
    "echo '{}' > specs/GO-1/state.json",
    "tee specs/GO-1/analysis.json",
    "sed -i 's/draft/approved/' specs/GO-1/spec.md",
    "sed -i 's/ready-for-review/reviewed/' specs/GO-1/spec.md",
])
def test_bash_write_bypass_blocked(repo, cmd):
    feature_branch(repo)
    assert bash(cmd, repo) == 2


def test_bash_reading_copy_of_protected_file_allowed(repo):
    feature_branch(repo)
    assert bash("cp deploy.yaml /tmp/backup.yaml", repo) == 0
    assert bash("cp /tmp/x.yaml deploy.yaml", repo) == 2
    assert bash("mv deploy.yaml /tmp/x.yaml", repo) == 2


def test_multiedit_is_checked(repo):
    r = hook("guard_write.py", {"tool_input": {"file_path": str(repo / "a.py"),
             "edits": [{"old_string": "x", "new_string": f'k = "{KEY}"'}]}}, repo)
    assert r.returncode == 2


def test_write_guards(repo):
    assert write("config.py", f'k = "{KEY}"', repo) == 2
    assert write("deploy.yaml", "a: 2", repo) == 2
    assert write("specs/GO-1/spec.md", "status: approved\n", repo) == 2
    assert write("specs/GO-1/spec.md", "---\nstatus: reviewed\n---\n", repo) == 2
    assert write("specs/GO-1/spec.md", "---\nstatus: ready-for-review\nreviewed_by:\n---\n", repo) == 0
    assert write("specs/GO-1/analysis.json", "{}", repo) == 2
    assert write("notes.md", "harmlos", repo) == 0


def run(script, *args, repo):
    return sh(["python3", "-I", str(SCRIPTS / script), *args], repo, env={"CLAUDE_PROJECT_DIR": str(repo)})


def spec(repo, key="GO-1", status="ready-for-review", body=""):
    d = repo / "specs" / key; d.mkdir(parents=True, exist_ok=True)
    (d / "spec.md").write_text(f"---\nstory: {key}\nstatus: {status}\nsize: S\nlabels: []\n---\n{body}",
                               encoding="utf-8")


def stage_code(repo):
    (repo / "app.py").write_text("x = 2\n", encoding="utf-8"); sh(["git", "add", "app.py"], repo)


FULL_SPEC = ("---\nstory: {key}\ntitle: Test\nstatus: ready-for-review\nsize: S\nlabels: []\n{extra}---\n"
             "## Ziel\nz\n## Akzeptanzkriterien\n| AC-ID | K |\n|---|---|\n| AC-X-01 | k |\n"
             "## Betroffene Dateien\n- `app.py`\n{body}")


def full_spec(repo, key="GO-1", extra="", body=""):
    d = repo / "specs" / key; d.mkdir(parents=True, exist_ok=True)
    (d / "spec.md").write_text(FULL_SPEC.format(key=key, extra=extra, body=body), encoding="utf-8")


def plan(repo, key="GO-1", refactoring="keins"):
    (repo / "specs" / key / "plan.md").write_text(
        f"# Plan\n## Tasks\n| 1 | t | AC-X-01 |\n## Refactoring\n{refactoring}\n", encoding="utf-8")


def prepare_for_approval(repo, mode="express", key="GO-1"):
    """Alles, was die gemeinsame Freigabe braucht: Spec, Analyse, Plan (Standard: Plan-Review)."""
    full_spec(repo, key)
    run("state.py", "init", key, mode, repo=repo)
    run("analysis.py", "complete", key, repo=repo)
    plan(repo, key)
    if mode == "standard":
        run("state.py", "record", key, "plan-review", "--result", "ok", repo=repo)


def test_standard_code_commit_needs_joint_approval_after_analysis_and_plan_review(repo):
    feature_branch(repo)
    full_spec(repo)
    run("state.py", "init", "GO-1", "standard", repo=repo)
    stage_code(repo)
    assert bash('git commit -m "GO-1: x"', repo) == 2                 # keine Freigabe
    assert run("state.py", "approve", "GO-1", "plan", "--by", "Franzi", repo=repo).returncode == 2  # Analyse fehlt
    run("analysis.py", "complete", "GO-1", repo=repo)
    plan(repo)
    r = run("state.py", "approve", "GO-1", "plan", "--by", "Franzi", repo=repo)
    assert r.returncode == 2 and "Plan-Review" in r.stderr             # Standard: Plan-Review fehlt
    run("state.py", "record", "GO-1", "plan-review", "--result", "ok", repo=repo)
    assert run("state.py", "approve", "GO-1", "plan", "--by", "Franzi", repo=repo).returncode == 0
    assert bash('git commit -m "GO-1: x"', repo) == 0


def test_express_needs_analysis_and_joint_approval(repo):
    feature_branch(repo)
    full_spec(repo)
    run("state.py", "init", "GO-1", "express", repo=repo)
    plan(repo)
    stage_code(repo)
    r = run("state.py", "approve", "GO-1", "plan", "--by", "Franzi", repo=repo)
    assert r.returncode == 2 and "Analyse" in r.stderr                 # Express ohne Analyse: keine Freigabe
    run("analysis.py", "complete", "GO-1", repo=repo)
    assert run("state.py", "approve", "GO-1", "plan", "--by", "Franzi", repo=repo).returncode == 0
    assert bash('git commit -m "GO-1: x"', repo) == 0


def test_open_critical_finding_blocks_approval_and_commit(repo):
    feature_branch(repo)
    prepare_for_approval(repo, "standard")
    run("analysis.py", "add", "GO-1", "kritisch", "app.py:1", "falsche Schnittstelle", repo=repo)
    stage_code(repo)
    assert run("state.py", "approve", "GO-1", "plan", "--by", "Franzi", repo=repo).returncode == 2
    assert bash('git commit -m "GO-1: x"', repo) == 2
    run("analysis.py", "resolve", "GO-1", "A1", "--by", "analyst (Re-Analyse)", "--reason", "Plan angepasst", repo=repo)
    assert run("state.py", "approve", "GO-1", "plan", "--by", "Franzi", repo=repo).returncode == 0
    assert bash('git commit -m "GO-1: x"', repo) == 0


def test_spec_only_commit_allowed_before_approval(repo):
    feature_branch(repo)
    spec(repo)
    run("state.py", "init", "GO-1", "standard", repo=repo)
    sh(["git", "add", "specs"], repo)
    assert bash('git commit -m "GO-1: Spec"', repo) == 0


def test_analysis_required_in_both_modes(repo):
    for mode in ("express", "standard"):
        spec(repo)
        run("state.py", "init", "GO-1", mode, repo=repo)
        assert run("analysis.py", "required", "GO-1", repo=repo).returncode == 0


def test_approve_needs_name_and_run(repo):
    assert run("state.py", "approve", "GO-1", "build", "--by", "Franzi", repo=repo).returncode == 2   # kein Lauf
    run("state.py", "init", "GO-1", "express", repo=repo)
    assert run("state.py", "approve", "GO-1", "build", "--by", " ", repo=repo).returncode == 2
    assert run("state.py", "approve", "GO-1", "acceptance", "--by", "Intent Owner", repo=repo).returncode == 0
    data = json.loads((repo / "specs" / "GO-1" / "state.json").read_text(encoding="utf-8"))
    assert data["approvals"]["acceptance"]["by"] == "Intent Owner"


def test_legacy_reviewed_spec_without_run_is_read_only_for_claude(repo):
    spec(repo, status="reviewed")
    r = hook("guard_write.py", {"tool_input": {"file_path": str(repo / "specs/GO-1/spec.md"),
             "old_string": "size: S", "new_string": "size: M"}}, repo)
    assert r.returncode == 2
    spec(repo, status="ready-for-review")
    r = hook("guard_write.py", {"tool_input": {"file_path": str(repo / "specs/GO-1/spec.md"),
             "old_string": "size: S", "new_string": "size: M"}}, repo)
    assert r.returncode == 0


def test_gate_reports_missing_approval(repo):
    prepare_for_approval(repo)
    run("gate.py", "GO-1", repo=repo)
    ev = json.loads((repo / "specs" / "GO-1" / "evidence.json").read_text(encoding="utf-8"))
    assert {r["check"]: r["passed"] for r in ev["results"]}["freigaben-analyse"] is False
    run("state.py", "approve", "GO-1", "plan", "--by", "Franzi", repo=repo)
    run("gate.py", "GO-1", repo=repo)
    ev = json.loads((repo / "specs" / "GO-1" / "evidence.json").read_text(encoding="utf-8"))
    assert {r["check"]: r["passed"] for r in ev["results"]}["freigaben-analyse"] is True


def hook_from_parent(script, payload, repo):
    """Hook so aufrufen, wie Claude Code es tut, wenn die Sitzung im Ordner über dem Repo startete."""
    parent = repo.parent
    cmd = ["bash", str(PYSH), "--fail-closed", str(SCRIPTS / script)]
    return sh(cmd, parent, env={"CLAUDE_PROJECT_DIR": str(parent)}, stdin=json.dumps(payload)).returncode


def test_guard_finds_repo_via_hook_cwd(repo):
    # Sitzung startete im übergeordneten Ordner, Claude arbeitet im Repo (auf main)
    assert hook_from_parent("guard_bash.py", {"cwd": str(repo), "tool_input": {"command": "git commit -m x"}}, repo) == 2


def test_guard_finds_repo_via_cd_and_git_c(repo):
    parent = str(repo.parent)
    assert hook_from_parent("guard_bash.py", {"cwd": parent, "tool_input": {"command": f"cd {repo.name} && git commit -m x"}}, repo) == 2
    assert hook_from_parent("guard_bash.py", {"cwd": parent, "tool_input": {"command": f"git -C {repo} commit -m x"}}, repo) == 2


def test_write_guard_finds_repo_via_target_file(repo):
    payload = {"cwd": str(repo.parent), "tool_input": {"file_path": str(repo / "deploy.yaml"), "content": "a: 2"}}
    assert hook_from_parent("guard_write.py", payload, repo) == 2
    payload = {"cwd": str(repo.parent), "tool_input": {"file_path": "r/deploy.yaml", "content": "a: 2"}}
    assert hook_from_parent("guard_write.py", payload, repo) == 2


def test_secret_scan_finds_committed_secret(repo):
    feature_branch(repo)
    (repo / "leak.py").write_text(f'k = "{KEY}"\n', encoding="utf-8")
    sh(["git", "add", "leak.py"], repo); sh(["git", "commit", "-qm", "leak"], repo)
    r = sh(["python3", "-I", str(SCRIPTS / "secret_scan.py")], repo, env={"CLAUDE_PROJECT_DIR": str(repo)})
    assert r.returncode == 1 and "leak.py" in r.stdout


def test_secret_scan_clean(repo):
    feature_branch(repo)
    r = sh(["python3", "-I", str(SCRIPTS / "secret_scan.py")], repo, env={"CLAUDE_PROJECT_DIR": str(repo)})
    assert r.returncode == 0


def ac(repo, spec_ids, tests):
    d = repo / "specs" / "GO-9"; d.mkdir(parents=True)
    (d / "spec.md").write_text("## AC\n" + "\n".join(f"| {i} | x |" for i in spec_ids) + "\n", encoding="utf-8")
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_a.py").write_text(tests, encoding="utf-8")
    return sh(["python3", "-I", str(SCRIPTS / "ac_id_check.py"), "GO-9"], repo, env={"CLAUDE_PROJECT_DIR": str(repo)})


def test_ac_id_exact_match_ok(repo):
    assert ac(repo, ["AC-AUTH-01"], "def test_ac_auth_01_login():\n    assert True\n").returncode == 0


def test_ac_id_prefix_is_not_coverage(repo):
    assert ac(repo, ["AC-S2-01"], "def test_ac_s2_014_x():\n    assert True\n").returncode == 1


def test_ac_id_in_comment_is_not_coverage(repo):
    assert ac(repo, ["AC-AUTH-01"], "# AC-AUTH-01\ndef test_something():\n    assert True\n").returncode == 1


def test_ac_id_skipped_test_not_counted(repo):
    t = "import pytest\n@pytest.mark.skip\ndef test_ac_auth_01_login():\n    assert True\n"
    assert ac(repo, ["AC-AUTH-01"], t).returncode == 1


def test_ac_id_mention_in_prose_needs_no_test(repo):
    d = repo / "specs" / "GO-9"; d.mkdir(parents=True)
    (d / "spec.md").write_text(
        "## Akzeptanzkriterien\n| AC-ID | Kriterium |\n|---|---|\n| AC-AUTH-01 | Login (siehe AC-ADMIN-02) |\n"
        "\n## Offene Fragen\n- Passt das zu AC-SEC-04?\n", encoding="utf-8")
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_a.py").write_text("def test_ac_auth_01_login():\n    assert True\n", encoding="utf-8")
    r = sh(["python3", "-I", str(SCRIPTS / "ac_id_check.py"), "GO-9"], repo, env={"CLAUDE_PROJECT_DIR": str(repo)})
    assert r.returncode == 0, r.stdout


def risk(repo, text, key="GO-5"):
    d = repo / "specs" / key; d.mkdir(parents=True, exist_ok=True)
    (d / "spec.md").write_text(text, encoding="utf-8")
    return json.loads(run("risk.py", key, repo=repo).stdout)


SPEC = """---
labels: [{labels}]
size: {size}
---
## Ziel
{ziel}

## Akzeptanzkriterien
| AC-ID | Kriterium | Quelle |
|---|---|---|
| AC-X-01 | k | Jira |

## Nicht-Ziele
- Kein Wechsel des Modells, keine Anbindung an SSO

## Betroffene Dateien
- `src/a.py`
{files}

## Datenschutz und Sicherheit
- [{pd}] Personenbezogene Daten
- [ ] Kundendokumente
- [ ] Authentifizierung oder Rechte
- [{sec}] Secrets oder Konfiguration
"""


def spec_text(labels="", size="S", ziel="Nutzer sehen ihre Fälle.", files="", pd=" ", sec=" "):
    return SPEC.format(labels=labels, size=size, ziel=ziel, files=files, pd=pd, sec=sec)


def test_risk_express_is_default(repo):
    assert risk(repo, spec_text()) == {"mode": "express", "reasons": []}


def test_risk_label_case_insensitive(repo):
    assert risk(repo, spec_text(labels="Stage-3"))["mode"] == "standard"


def test_risk_regulated_check_forces_standard(repo):
    assert risk(repo, spec_text(sec="x"))["mode"] == "standard"


def test_risk_personal_data_alone_stays_express(repo):
    # Datenschutzprüfung läuft in beiden Modi, personenbezogene Daten allein heißt nicht Standard
    assert risk(repo, spec_text(pd="x"))["mode"] == "express"


def test_risk_size_l_goes_back_to_splitting(repo):
    assert risk(repo, spec_text(size="L"))["mode"] == "split"


def test_risk_keywords_only_in_goal_and_criteria(repo):
    with (repo / "storyflow.toml").open("a", encoding="utf-8") as fh:
        fh.write('standard_keywords=["SSO"]\n')                     # ergänzt [risk]
    assert risk(repo, spec_text())["mode"] == "express"              # nur in Nicht-Zielen
    assert risk(repo, spec_text(ziel="Anmeldung über SSO."))["mode"] == "standard"


def test_risk_reads_every_file_line(repo):
    with (repo / "storyflow.toml").open("a", encoding="utf-8") as fh:
        fh.write('standard_paths=["src/c.py"]\n')
    files = "- `src/b.py` (neu)\n- `src/c.py`"
    r = risk(repo, spec_text(files=files))
    assert r["mode"] == "standard" and any("src/c.py" in x for x in r["reasons"])


def test_risk_legacy_all_checkboxes(repo):
    with (repo / "storyflow.toml").open("a", encoding="utf-8") as fh:
        fh.write("checked_boxes_force_standard=true\n")
    assert risk(repo, spec_text(pd="x"))["mode"] == "standard"


def test_fail_closed_without_python(repo):
    r = sh(["/bin/bash", str(PYSH), "--fail-closed", str(SCRIPTS / "guard_bash.py")], repo,
           env={"PATH": "/nonexistent", "CLAUDE_PROJECT_DIR": str(repo)}, stdin='{"tool_input":{"command":"ls"}}')
    assert r.returncode == 2 and "Python 3.11+" in r.stderr


def test_fail_closed_on_broken_config(repo):
    (repo / "storyflow.toml").write_text("[project\nkaputt", encoding="utf-8")
    assert bash("ls", repo) == 2


def test_passthrough_exit_code_for_skills(repo):
    # state.py fix-attempt meldet Exit 3 beim Limit; der Launcher darf das nicht verändern
    env = {"CLAUDE_PROJECT_DIR": str(repo)}
    codes = [sh(["bash", str(PYSH), str(SCRIPTS / "state.py"), "fix-attempt", "GO-1", "--cause", "R1"], repo, env=env).returncode
             for _ in range(4)]
    assert codes == [0, 0, 0, 3]
