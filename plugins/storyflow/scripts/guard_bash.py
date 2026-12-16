#!/usr/bin/env python3
"""PreToolUse-Hook für Bash: blockiert gefährliche Befehle.

Exit-Code 2 blockiert den Aufruf; die Meldung auf stderr sieht Claude.
Geblockt werden:
- Push auf geschützte Branches (main/master oder laut storyflow.toml), auch als
  "+main", "HEAD:main", "refs/heads/main", mit "git -C <pfad>" oder als nackter Push
  von einem geschützten Branch aus
- Force-Push
- Mergen von Pull Requests (gh pr merge, REST pulls/<n>/merge)
- Code-Commits ohne gültige gemeinsame Freigabe, vor abgeschlossener Analyse oder mit
  nicht freigegebenem Refactoring (state.py can-build)
- Schreibzugriffe per Shell (>, tee, sed -i, mv, cp, rm) auf geschützte Dateien, die
  Zustandsdateien, gesperrte spec.md/plan.md und die Zeile 'unlock:' (Spec-Lock)
- Befehle aus guard.blocked_commands der Projekt-Konfiguration

Das ist ein Sicherheitsgurt, kein Tresor: Wer Shell und Python frei nutzen darf, kann
Muster umgehen. Verbindlich sind Branch-Schutz und Review in GitHub.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import load_config, use_project_of  # noqa: E402

GIT = r"\bgit\s+(?:-[Cc]\s+\S+\s+)*"
SWITCH = GIT + r"(?:switch|checkout)\b"
SWITCH_HINT = (" Der Befehl wechselt auch den Branch. Der Hook prüft den Branch vor der Ausführung:"
               " Branch-Wechsel allein ausführen, Commit/Push danach als eigenen Befehl.")
WRITE = r"(?:>>?|\btee\b(?:\s+-a)?|\bsed\s+-[a-zA-Z]*i\S*|\bperl\s+-[a-zA-Z]*i\S*|\brm\b)"
COPY = r"\b(?:cp|mv|ln)\b([^|;&\n]*)"
STATE_FILES = ("analysis.json", "state.json", "evidence.json", "reviews.json")


def _git(*args: str) -> str:
    import subprocess
    from _config import project_dir
    try:
        return subprocess.run(["git", *args], cwd=project_dir(), capture_output=True,
                              text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def block(reason: str) -> None:
    print(f"storyflow-guard: blockiert – {reason}", file=sys.stderr)
    sys.exit(2)


HEREDOC = re.compile(r"<<(-?)\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2")


def strip_heredocs(cmd: str) -> str:
    """Entfernt den Inhalt von Heredocs. Die Startzeile (mit dem Umleitungsziel) bleibt.

    Text innerhalb eines Heredocs ist Inhalt, kein Befehl: Eine Markdown-Zeile wie
    "> Hinweis zu CLAUDE.md" darf nicht als Umleitung in CLAUDE.md gelten (v0.2.6 blockierte
    das fälschlich).
    """
    lines = cmd.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        delims = [(m.group(1) == "-", m.group(3)) for m in HEREDOC.finditer(line)]
        i += 1
        for strip_tabs, delim in delims:
            while i < len(lines):
                body = lines[i].lstrip("\t") if strip_tabs else lines[i]
                i += 1
                if body == delim:
                    break
    return "\n".join(out)


def writes_to(cmd: str, token: str) -> bool:
    """Schreibt der Befehl (heuristisch) in eine Datei, deren Pfad `token` enthält?"""
    if not token:
        return False
    if re.search(WRITE + r"[^|;&\n]*" + re.escape(token), cmd):
        return True
    for m in re.finditer(COPY, cmd):          # cp/mv/ln: Ziel ist das letzte Argument
        args = [a for a in m.group(1).split() if not a.startswith("-")]
        if args and token in args[-1]:
            return True
        if args and m.group(0).lstrip().startswith("mv") and any(token in a for a in args[:-1]):
            return True                       # mv entfernt auch die Quelle
    return False


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)
    cmd = (payload.get("tool_input") or {}).get("command", "")
    if not cmd:
        sys.exit(0)

    # Projekt am Arbeitsordner der Sitzung festmachen (Hook-Eingabe "cwd"), bei "git -C <pfad>"
    # an diesem Pfad, und bei "cd <pfad> && …" am Ziel von cd.
    start = Path(payload.get("cwd") or ".")
    m = re.search(r"^\s*cd\s+(\"[^\"]+\"|'[^']+'|\S+)\s*(?:&&|;)", cmd) or re.search(r"\bgit\s+-C\s+(\"[^\"]+\"|'[^']+'|\S+)", cmd)
    if m:
        start = start / Path(m.group(1).strip("\"'")).expanduser()
    use_project_of(start)

    cfg = load_config()
    protected = cfg["branching"]["protected"]

    # Jeden Push-Befehl einzeln prüfen, nur bis zum Ende seines Befehlsteils (&&, ||, ;, |,
    # Zeilenende). Sonst galt z. B. das "-f" eines folgenden "gh api … -f title=…" als
    # Force-Push (v0.2.8, Cloud-Testlauf).
    for push in re.finditer(GIT + r"push\b([^;&|\n]*)", cmd):
        tail = push.group(1)
        if re.search(r"(--force\b|--force-with-lease\b|\s-f\b|\s\+[\w/.\-:]+)", tail):
            block("Force-Push ist nicht erlaubt (auch nicht als +Refspec).")
        branch = _git("rev-parse", "--abbrev-ref", "HEAD")
        if branch in protected:
            block(f"Push von geschütztem Branch '{branch}'. Arbeite über Feature-Branch und PR."
                  + (SWITCH_HINT if re.search(SWITCH, cmd) else ""))
        for br in protected:
            if re.search(rf"(?:^|[\s:+]|refs/heads/){re.escape(br)}(?=\s|$)", tail):
                block(f"Push auf geschützten Branch '{br}'. Arbeite über Feature-Branch und PR.")

    # Mergen macht nie Claude (P0-10): weder per gh noch per REST-API
    if re.search(r"\bgh\s+pr\s+merge\b", cmd) or re.search(r"pulls/\d+/merge\b", cmd):
        block("Mergen ist Sache eines Menschen. Claude setzt den PR nur auf 'Ready for Review'.")

    if re.search(GIT + r"(commit|merge)\b", cmd):
        branch = _git("rev-parse", "--abbrev-ref", "HEAD")
        if branch in protected:
            block(f"Commit/Merge direkt auf '{branch}'. Lege zuerst einen Feature-Branch an."
                  + (SWITCH_HINT if re.search(SWITCH, cmd) else ""))

    # Freigabe-Gate: Code-Commits erst nach Build-Freigabe, im Standard-Modus mit Spec-Status
    # 'reviewed', und wenn das Analyse-Gate offen ist. Commits, die nur specs/ ändern, bleiben erlaubt.
    if re.search(GIT + r"commit\b", cmd):
        key_rx = rf"{re.escape(cfg['project']['key'])}-[A-Z0-9]+"
        m = re.search(key_rx, _git("rev-parse", "--abbrev-ref", "HEAD"))
        if m:
            changed = set(_git("diff", "--cached", "--name-only").splitlines())
            if re.search(r"\s-[a-zA-Z]*a", cmd) or "--all" in cmd:
                changed |= set(_git("diff", "--name-only").splitlines())
            spec_prefix = cfg["project"]["spec_dir"].rstrip("/") + "/"
            code_changes = [f for f in changed if f and not f.startswith(spec_prefix)]
            if code_changes:
                from state import build_allowed
                ok, msg = build_allowed(m.group(0))
                if not ok:
                    block(msg)

    # Schreiben per Shell auf geschützte Dateien (Gegenstück zu guard_write.py).
    # Schreibziele nur außerhalb von Heredoc-Inhalten suchen; die Prüfung auf den
    # Spec-Status läuft dagegen über den ganzen Befehl (sonst Schlupfloch per Heredoc).
    targets = strip_heredocs(cmd)
    for pattern in cfg["guard"]["protected_paths"]:
        token = pattern.split("*")[0] if "*" in pattern else pattern
        if writes_to(targets, token):
            block(f"Schreibzugriff per Shell auf geschützten Pfad '{pattern}'. Änderung nur durch Menschen.")
    for name in STATE_FILES:
        if writes_to(targets, name):
            block(f"'{name}' wird nur über die Storyflow-Skripte geändert (analysis.py, state.py, gate.py).")
    if writes_to(targets, "spec.md") and re.search(r"\b(reviewed|approved)\b", cmd):
        block("Freigaben setzt nicht der Spec-Status, sondern ein Mensch über die gemeinsame Freigabe.")
    if writes_to(targets, "spec.md") and re.search(r"\bunlock\s*:", cmd):
        block("Die Zeile 'unlock:' setzt nur ein Mensch (menschlicher Unlock der Spec).")
    # Spec-Lock: freigegebene spec.md/plan.md auch per Shell nicht ändern
    spec_prefix = re.escape(cfg["project"]["spec_dir"].rstrip("/"))
    from state import spec_locked
    for story, kind in set(re.findall(spec_prefix + r"/([^/\s'\"]+)/(spec|plan)\.md", targets)):
        if writes_to(targets, f"{story}/{kind}.md") and spec_locked(story):
            block(f"{kind}.md von {story} ist nach der gemeinsamen Freigabe gesperrt (nur menschlicher Unlock).")

    for pattern in cfg["guard"]["blocked_commands"]:
        if re.search(pattern, cmd):
            block(f"Befehl passt auf gesperrtes Muster '{pattern}' (storyflow.toml).")

    sys.exit(0)


if __name__ == "__main__":
    main()
