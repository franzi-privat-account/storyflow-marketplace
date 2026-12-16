#!/usr/bin/env python3
"""PreToolUse-Hook für Write/Edit: schützt Dateien, Secrets und menschliche Gates.

Geblockt wird, wenn Claude
- eine Datei aus guard.protected_paths ändert,
- Inhalte schreibt, die wie ein Secret aussehen,
- in einer Spec den Status 'reviewed' setzt. Diese Freigabe ist dem Intent Owner
  vorbehalten (Spec-Runde), siehe Constitution.
- eine Spec ändert, die schon 'reviewed' ist. Gebaut wird, was der Intent Owner geprüft
  hat. Für Änderungen setzt ein Mensch den Status zurück auf 'ready-for-review'.
"""
from __future__ import annotations

import fnmatch
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import load_config, project_dir, use_project_of  # noqa: E402
from secret_scan import find_secrets  # noqa: E402


def block(reason: str) -> None:
    print(f"storyflow-guard: blockiert – {reason}", file=sys.stderr)
    sys.exit(2)


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)
    tool_input = payload.get("tool_input") or {}
    file_path = tool_input.get("file_path", "")
    new_text = tool_input.get("content") or tool_input.get("new_string") or ""
    for edit in tool_input.get("edits") or []:          # MultiEdit
        new_text += "\n" + (edit.get("new_string") or "")
    if not file_path:
        sys.exit(0)

    # Projekt an der Zieldatei festmachen, nicht am Startordner der Sitzung
    target_path = Path(file_path)
    if not target_path.is_absolute():
        target_path = Path(payload.get("cwd") or ".") / target_path
    use_project_of(target_path.parent)

    try:
        rel = str(target_path.resolve().relative_to(project_dir()))
    except ValueError:
        rel = file_path

    cfg = load_config()
    for pattern in cfg["guard"]["protected_paths"]:
        if fnmatch.fnmatch(rel, pattern):
            block(f"'{rel}' ist geschützt (guard.protected_paths). Änderung nur durch Menschen oder eigene Infra-Story.")

    if re.search(r"(^|/)(analysis|state|evidence)\.json$", rel):
        block(f"'{rel}' wird nur über die Storyflow-Skripte geändert (analysis.py, state.py, gate.py).")

    hits = find_secrets(new_text)
    if hits:
        block(f"Inhalt sieht nach Secret aus ({', '.join(sorted(set(hits)))}). Secrets gehören in den Key Vault bzw. die Umgebung.")

    if re.search(r"(^|/)spec\.md$", rel):
        if re.search(r"^status:\s*(reviewed|approved)\b", new_text, re.MULTILINE):
            block("Den Spec-Status 'reviewed' setzt nur der Intent Owner. Setze 'status: ready-for-review' "
                  "und bitte um Freigabe in der Spec-Runde.")
        target = target_path
        if target.is_file() and re.search(r"^status:\s*(reviewed|approved)\b",
                                          target.read_text(encoding="utf-8", errors="ignore"), re.MULTILINE):
            block("Diese Spec ist freigegeben ('reviewed'). Änderungen nur, wenn ein Mensch den Status "
                  "zurück auf 'ready-for-review' setzt und der Intent Owner neu freigibt.")

    sys.exit(0)


if __name__ == "__main__":
    main()
