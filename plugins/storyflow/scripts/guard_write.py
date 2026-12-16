#!/usr/bin/env python3
"""PreToolUse-Hook für Write/Edit: schützt Dateien, Secrets und menschliche Gates.

Geblockt wird, wenn Claude
- eine Datei aus guard.protected_paths ändert,
- Inhalte schreibt, die wie ein Secret aussehen,
- in einer Spec den Status 'reviewed'/'approved' setzt (Freigaben laufen über state.py und
  den Menschen, nicht über den Spec-Status),
- spec.md oder plan.md einer Story ändert, deren gemeinsame Freigabe gültig ist (Spec-Lock),
- die Zeile `unlock:` im Frontmatter einer Spec setzt oder ändert. Entsperren darf nur ein
  Mensch; danach ist die Freigabe ungültig und es wird neu freigegeben (state.py).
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

    if re.search(r"(^|/)(analysis|state|evidence|reviews)\.json$", rel):
        block(f"'{rel}' wird nur über die Storyflow-Skripte geändert (analysis.py, state.py, review.py, gate.py).")

    hits = find_secrets(new_text)
    if hits:
        block(f"Inhalt sieht nach Secret aus ({', '.join(sorted(set(hits)))}). Secrets gehören in den Key Vault bzw. die Umgebung.")

    m_story = re.search(r"(?:^|/)([^/]+)/(spec|plan)\.md$", rel)
    if m_story:
        story, kind = m_story.group(1), m_story.group(2)
        current = target_path.read_text(encoding="utf-8", errors="ignore") if target_path.is_file() else ""
        if kind == "spec":
            if re.search(r"^status:\s*(reviewed|approved)\b", new_text, re.MULTILINE):
                block("Freigaben setzt nicht der Spec-Status, sondern ein Mensch über die gemeinsame "
                      "Freigabe (state.py approve <KEY> plan nach seinem ausdrücklichen Ja).")
            from state import frontmatter_value
            cur_unlock = frontmatter_value(current, "unlock")
            for val in re.findall(r"^unlock:[ \t]*(.*)$", new_text, re.MULTILINE):
                if re.sub(r"\s+#.*$", "", val).strip() != cur_unlock:
                    block("Die Zeile 'unlock:' setzt nur ein Mensch (menschlicher Unlock der Spec).")
            if (re.search(r"^status:\s*(reviewed|approved)\b", current, re.MULTILINE)
                    and not (target_path.parent / "state.json").exists()):
                block("Diese Spec ist freigegeben ('reviewed'). Änderungen nur nach menschlichem Unlock.")
        from state import spec_locked
        if spec_locked(story):
            block(f"{kind}.md von {story} ist nach der gemeinsamen Freigabe gesperrt. Änderungen nur, wenn "
                  "ein Mensch die Spec entsperrt (Zeile 'unlock: <Name> <Datum>' im Frontmatter); danach "
                  "wird erneut gemeinsam freigegeben.")

    sys.exit(0)


if __name__ == "__main__":
    main()
