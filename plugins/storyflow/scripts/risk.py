#!/usr/bin/env python3
"""Risk-Router: entscheidet Express, Standard oder "schneiden" – deterministisch, nachvollziehbar.

Aufruf: risk.py <STORY-KEY>
Gibt JSON aus: {"mode": "express|standard|split", "reasons": [...]}.
Exit 0 bei express/standard, Exit 3 bei split (Story wird nicht umgesetzt, sondern geschnitten).

Zwei Stufen:
1. Claude beschreibt die Risiken semantisch in der Spec, Abschnitt "## Risikomerkmale"
   (Checkliste aus der Vorlage, ehrlich ankreuzen, Begründung je Punkt in einem Halbsatz).
2. Dieses Skript entscheidet reproduzierbar aus der Spec und storyflow.toml [risk]:
   - split_sizes:             Größen, die nicht umgesetzt, sondern geschnitten werden (L, XL)
   - standard_features:       angekreuzte Risikomerkmale, die Standard auslösen
   - standard_checks:         angekreuzte Punkte unter "Datenschutz und Sicherheit" ("*" = alle)
   - standard_paths:          Glob-Muster für Dateien unter "Betroffene Dateien"
   - standard_keywords:       Stichwörter, gesucht nur in "Ziel" und "Akzeptanzkriterien"
   - always_standard_labels:  Jira-Labels (ohne Groß/Klein)
Express und Standard haben dieselbe Mindestqualität (Analyse, Code- und Test-Review, volle
Testsuite). Standard prüft tiefer: unabhängiges Plan-Review, ein Builder pro Task, tieferes Review.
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


def _checked(text: str, heading: str) -> list[str]:
    return [i.strip() for i in re.findall(r"^\s*-\s*\[[xX]\]\s*(.+)$", _section(text, heading), re.MULTILINE)]


def route_result(text: str, rules: dict) -> tuple[str, list[str]]:
    split_sizes = rules.get("split_sizes") or rules.get("standard_sizes") or ["L", "XL"]
    size = re.search(r"^size:\s*(\w+)", text, re.MULTILINE)
    if size and size.group(1).upper() in {s.upper() for s in split_sizes}:
        return "split", [f"Größe {size.group(1)}: Story in 2–4 Stories der Größe S/M schneiden, nicht umsetzen"]
    reasons = route(text, rules)
    return ("standard" if reasons else "express"), reasons


def route(text: str, rules: dict) -> list[str]:
    reasons: list[str] = []

    for item in _checked(text, "Risikomerkmale"):
        name = item.split(":")[0].split("–")[0].strip()
        if any(name.lower().startswith(f.lower()) for f in rules.get("standard_features", [])):
            reasons.append(f"Risikomerkmal angekreuzt: {item}")

    checks = ["*"] if rules.get("checked_boxes_force_standard") is True else rules.get("standard_checks", [])
    for item in _checked(text, "Datenschutz und Sicherheit"):
        if "*" in checks or any(item.lower().startswith(c.lower()) for c in checks):
            reasons.append(f"Regulierter Bereich angekreuzt: {item}")

    touches = re.findall(r"^\s*-\s*`?([\w./*\-]+)`?(?:[ \t].*)?$", _section(text, "Betroffene Dateien"), re.MULTILINE)
    for t in touches:
        for pattern in rules.get("standard_paths", []):
            if fnmatch.fnmatch(t, pattern):
                reasons.append(f"Datei '{t}' fällt unter '{pattern}'")

    scope = (_section(text, "Ziel") + "\n" + _section(text, "Akzeptanzkriterien")).lower()
    for kw in rules.get("standard_keywords", []):
        if kw.lower() in scope:
            reasons.append(f"Stichwort '{kw}' in Ziel oder Akzeptanzkriterien")

    labels = re.findall(r"^labels:\s*\[(.*)\]", text, re.MULTILINE)
    label_set = {l.strip().strip("'\"").lower() for group in labels for l in group.split(",") if l.strip()}
    for lab in rules.get("always_standard_labels", []):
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
    mode, reasons = route_result(spec.read_text(encoding="utf-8"), load_config()["risk"])
    print(json.dumps({"mode": mode, "reasons": reasons}, ensure_ascii=False, indent=2))
    return 3 if mode == "split" else 0


if __name__ == "__main__":
    sys.exit(main())
