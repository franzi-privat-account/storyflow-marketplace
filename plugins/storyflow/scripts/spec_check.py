#!/usr/bin/env python3
"""Prüft die Form einer Spec, bevor sie weiterverarbeitet wird.

Aufruf: spec_check.py <STORY-KEY>
Exit 0 = Form in Ordnung, 1 = Fehler (Liste auf stdout).

Geprüft wird:
- Frontmatter zwischen zwei Zeilen '---' vorhanden
- jede Zeile im Frontmatter ist 'schlüssel: wert' (mit Leerzeichen nach dem Doppelpunkt),
  ein Kommentar, eine Leerzeile oder eine eingerückte Fortsetzung. Ein Fehler wie
  'reviewed_at:14.12.2026' (erster Live-Testlauf) macht das Frontmatter ungültig.
- Pflichtfelder story, title, status, size; status ist draft | ready-for-review | reviewed
- Ist PyYAML installiert, wird das Frontmatter zusätzlich als YAML geparst
- Tabelle "Akzeptanzkriterien" mit mindestens einer AC-ID in Spalte 1

Ein Mensch, der eine freigegebene Spec von Hand ändert, sieht so sofort, wenn das
Format kaputt ist. Claude darf eine freigegebene Spec nicht ändern und meldet den Fehler.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import load_config, spec_dir  # noqa: E402

STATUSES = {"draft", "ready-for-review", "reviewed"}
REQUIRED = ("story", "title", "status", "size")
KEY_LINE = re.compile(r"^[A-Za-z_][\w-]*:(?:\s|$)")


def check(text: str, ac_pattern: str) -> list[str]:
    errors: list[str] = []
    text = text.replace("\r\n", "\n")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not m:
        return ["Frontmatter fehlt: Die Datei muss mit '---' beginnen und den Kopf mit '---' abschließen."]
    fm = m.group(1)
    values: dict[str, str] = {}
    for n, line in enumerate(fm.split("\n"), start=2):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or line[:1] in (" ", "\t", "-"):
            continue
        if not KEY_LINE.match(line):
            hint = ""
            if re.match(r"^[A-Za-z_][\w-]*:\S", line):
                hint = " (nach dem Doppelpunkt fehlt ein Leerzeichen)"
            errors.append(f"Zeile {n}: '{line}' ist kein gültiges 'schlüssel: wert'{hint}.")
            continue
        key, _, val = line.partition(":")
        values[key.strip()] = re.sub(r"\s+#.*$", "", val).strip()
    for key in REQUIRED:
        if not values.get(key):
            errors.append(f"Pflichtfeld '{key}' fehlt oder ist leer.")
    status = values.get("status", "")
    if status and status not in STATUSES:
        errors.append(f"status '{status}' ist unbekannt. Erlaubt: {', '.join(sorted(STATUSES))}.")
    try:
        import yaml  # type: ignore
        try:
            yaml.safe_load(fm)
        except yaml.YAMLError as e:  # pragma: no cover - je nach PyYAML-Version
            errors.append("Frontmatter ist kein gültiges YAML: " + " ".join(str(e).split()))
    except ImportError:
        pass
    body = text[m.end():]
    section = re.search(r"^##+\s*Akzeptanzkriterien.*?$(.*?)(?=^##\s|\Z)", body, re.MULTILINE | re.DOTALL)
    if not section:
        errors.append("Abschnitt '## Akzeptanzkriterien' fehlt.")
    elif not re.search(r"^\s*\|\s*" + ac_pattern + r"\s*\|", section.group(1), re.MULTILINE):
        errors.append("Die Tabelle 'Akzeptanzkriterien' hat keine AC-ID in der ersten Spalte.")
    return errors


def main() -> int:
    if len(sys.argv) < 2:
        print("Aufruf: spec_check.py <STORY-KEY>", file=sys.stderr)
        return 2
    spec = spec_dir(sys.argv[1]) / "spec.md"
    if not spec.exists():
        print(f"{spec} fehlt.")
        return 1
    errors = check(spec.read_text(encoding="utf-8"), load_config()["ac_ids"]["pattern"])
    if errors:
        print(f"Spec {sys.argv[1]} hat Formfehler:")
        for e in errors:
            print(f"- {e}")
        return 1
    print(f"Spec {sys.argv[1]}: Form in Ordnung.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
