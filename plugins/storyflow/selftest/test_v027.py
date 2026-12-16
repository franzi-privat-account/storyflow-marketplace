"""Selbsttests für v0.2.7: Befunde aus dem ersten Live-Testlauf."""
import json

import pytest

from test_storyflow import bash, feature_branch, repo, run  # noqa: F401  (repo ist eine Fixture)

HD = "<<" + "EOF"  # Heredoc-Start; so geschrieben, damit der Testtext selbst kein Heredoc ist


# --- Guard: Heredoc-Inhalt ist kein Schreibziel (Live-Fehlalarm im ersten Testlauf) ----------------

@pytest.mark.parametrize("body", [
    "> Hinweis, siehe CLAUDE.md",                  # Markdown-Zitat im PR-Text
    "Das Gate schreibt -> specs/GO-1/evidence.json",  # Pfeil plus Zustandsdatei im Fließtext
    "tee deploy.yaml ist nur ein Wort im Text",
])
def test_heredoc_body_is_not_a_write_target(repo, body):
    feature_branch(repo)
    cmd = f"cat > /tmp/pr_body.md {HD}\n{body}\nEOF"
    assert bash(cmd, repo) == 0


@pytest.mark.parametrize("cmd", [
    f"cat > CLAUDE.md {HD}\nneu\nEOF",
    f"cat >> deploy.yaml {HD}\nb: 2\nEOF",
    f"cat > specs/GO-1/state.json {HD}\n{{}}\nEOF",
    f"cat {HD} > CLAUDE.md\nneu\nEOF",
])
def test_heredoc_into_protected_file_still_blocked(repo, cmd):
    feature_branch(repo)
    assert bash(cmd, repo) == 2


def test_heredoc_setting_reviewed_status_still_blocked(repo):
    feature_branch(repo)
    cmd = f"cat > specs/GO-1/spec.md {HD}\n---\nstatus: reviewed\n---\nEOF"
    assert bash(cmd, repo) == 2


def test_heredoc_with_dash_and_quoted_delimiter(repo):
    feature_branch(repo)
    cmd = "cat > /tmp/x.md <<-'END'\n\t> siehe CLAUDE.md\n\tEND\necho fertig"
    assert bash(cmd, repo) == 0
    cmd = "cat > /tmp/x.md <<-'END'\n\tx\n\tEND\necho a > CLAUDE.md"   # nach dem Heredoc: echt
    assert bash(cmd, repo) == 2


# --- Form der Spec (Live-Fehler "reviewed_at:14.12.2026") -------------------------------

GOOD = """---
story: GO-1
title: Titel
status: reviewed           # Kommentar ist erlaubt
size: S
labels: [stage-2]
reviewed_by: Franziska Hirzinger
reviewed_at: 2026-12-14
---
# GO-1

## Akzeptanzkriterien
| AC-ID | Kriterium | Quelle |
|---|---|---|
| AC-X-01 | k | Jira |
"""


def write_spec(repo, text, key="GO-1"):
    d = repo / "specs" / key
    d.mkdir(parents=True, exist_ok=True)
    (d / "spec.md").write_text(text, encoding="utf-8")


def test_spec_check_accepts_valid_spec(repo):
    write_spec(repo, GOOD)
    r = run("spec_check.py", "GO-1", repo=repo)
    assert r.returncode == 0, r.stdout


def test_spec_check_reports_missing_space_after_colon(repo):
    write_spec(repo, GOOD.replace("reviewed_at: 2026-12-14", "reviewed_at:14.12.2026"))
    r = run("spec_check.py", "GO-1", repo=repo)
    assert r.returncode == 1 and "Leerzeichen" in r.stdout and "reviewed_at" in r.stdout


@pytest.mark.parametrize("change, expect", [
    (("status: reviewed           # Kommentar ist erlaubt", "status: approvd"), "status"),
    (("title: Titel\n", ""), "title"),
    (("| AC-X-01 | k | Jira |", "| – | k | Jira |"), "AC-ID"),
    (("---\nstory", "story"), "Frontmatter"),
])
def test_spec_check_reports_form_errors(repo, change, expect):
    write_spec(repo, GOOD.replace(*change, 1))
    r = run("spec_check.py", "GO-1", repo=repo)
    assert r.returncode == 1 and expect in r.stdout


def test_gate_contains_spec_format_check(repo):
    write_spec(repo, GOOD.replace("reviewed_at: 2026-12-14", "reviewed_at:14.12.2026"))
    run("state.py", "init", "GO-1", "express", repo=repo)
    run("gate.py", "GO-1", repo=repo)
    ev = json.loads((repo / "specs" / "GO-1" / "evidence.json").read_text(encoding="utf-8"))
    assert {r["check"]: r["passed"] for r in ev["results"]}["spec-format"] is False


def test_gate_hints_at_virtualenv_when_packages_missing(repo):
    with (repo / "storyflow.toml").open("a", encoding="utf-8") as fh:
        fh.write('[tests]\ncommand = "python3 -c \\"import paket_das_es_nicht_gibt\\""\n')
    write_spec(repo, GOOD)
    r = run("gate.py", "GO-1", repo=repo)
    assert "virtuellen Umgebung" in r.stdout


def test_state_survives_closed_output_pipe(repo):
    import subprocess
    from test_storyflow import SCRIPTS
    p = subprocess.run(f'python3 -I "{SCRIPTS / "state.py"}" init GO-1 express | head -c 1',
                       shell=True, cwd=repo, capture_output=True, text=True,
                       env={"CLAUDE_PROJECT_DIR": str(repo), "PATH": "/usr/bin:/bin:/usr/local/bin"})
    assert "Traceback" not in p.stderr
    assert (repo / "specs" / "GO-1" / "state.json").exists()
