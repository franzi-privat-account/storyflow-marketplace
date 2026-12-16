#!/usr/bin/env python3
"""Risk-Router: entscheidet Express oder Standard – deterministisch, nachvollziehbar.

Aufruf: risk.py <STORY-KEY>
Gibt JSON aus: {"mode": "express|standard", "reasons": [...]}.

Express ist der Normalfall. Standard gilt, wenn die Story groß ist
("epic-sized") oder einen regulierten Bereich berührt. Was reguliert ist, legt das
Projekt in storyflow.toml [risk] fest:
- standard_sizes:          Größen aus dem Spec-Frontmatter (Standard: L, XL)
- standard_checks:         angekreuzte Punkte unter "Datenschutz und Sicherheit" ("*" = alle)
- standard_paths:          Glob-Muster für Dateien unter "Betroffene Dateien"
- standard_keywords:       Stichwörter, gesucht nur in "Ziel" und "Akzeptanzkriterien"
- always_standard_labels:  Jira-Labels (ohne Groß/Klein)
Personenbezogene Daten allein machen keinen Standard-Lauf: Die Datenschutzprüfung läuft
in beiden Modi (siehe /storyflow:verify).
Der Mensch kann hochstufen, aber nicht ohne Begründung herabstufen.
"""
from __future__ import annotations

import fnmatch
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import load_config, spec_dir  # noqa: E402


def _section(text: str, heading: str) -> str:
    m = re.search(rf"^##+\s*{re.escape(heading)}.*?$(.*?)(?=^##\s|\Z)", text, re.MULTILINE | re.DOTALL)
    return m.group(1) if m else ""


def route(text: str, rules: dict) -> list[str]:
    reasons: list[str] = []

    size = re.search(r"^size:\s*(\w+)", text, re.MULTILINE)
    if size and size.group(1).upper() in {s.upper() for s in rules["standard_sizes"]}:
        reasons.append(f"Größe {size.group(1)} (epic-sized) – Schnitt prüfen")

    checks = ["*"] if rules.get("checked_boxes_force_standard") is True else rules["standard_checks"]
    checked = re.findall(r"^\s*-\s*\[[xX]\]\s*(.+)$", _section(text, "Datenschutz und Sicherheit"), re.MULTILINE)
    for item in checked:
        item = item.strip()
        if "*" in checks or any(item.lower().startswith(c.lower()) for c in checks):
            reasons.append(f"Regulierter Bereich angekreuzt: {item}")

    touches = re.findall(r"^\s*-\s*`?([\w./*\-]+)`?(?:[ \t].*)?$", _section(text, "Betroffene Dateien"), re.MULTILINE)
    for t in touches:
        for pattern in rules["standard_paths"]:
            if fnmatch.fnmatch(t, pattern):
                reasons.append(f"Datei '{t}' fällt unter '{pattern}'")

    scope = (_section(text, "Ziel") + "\n" + _section(text, "Akzeptanzkriterien")).lower()
    for kw in rules["standard_keywords"]:
        if kw.lower() in scope:
            reasons.append(f"Stichwort '{kw}' in Ziel oder Akzeptanzkriterien")

    labels = re.findall(r"^labels:\s*\[(.*)\]", text, re.MULTILINE)
    label_set = {l.strip().strip("'\"").lower() for group in labels for l in group.split(",") if l.strip()}
    for lab in rules["always_standard_labels"]:
        if lab.lower() in label_set:
            reasons.append(f"Label '{lab}'")
    return reasons


def main() -> int:
    if len(sys.argv) < 2:
        print("Aufruf: risk.py <STORY-KEY>", file=sys.stderr)
        return 2
    spec = spec_dir(sys.argv[1]) / "spec.md"
    if not spec.exists():
        print(json.dumps({"mode": "standard", "reasons": ["Keine Spec vorhanden – im Zweifel Standard"]},
                         ensure_ascii=False))
        return 0
    reasons = route(spec.read_text(encoding="utf-8"), load_config()["risk"])
    print(json.dumps({"mode": "standard" if reasons else "express", "reasons": reasons},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
