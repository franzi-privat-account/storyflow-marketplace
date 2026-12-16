#!/usr/bin/env python3
"""Traceability-Gate: jede AC-ID der Spec braucht mindestens einen Test mit der ID im Namen.

Aufruf: ac_id_check.py <STORY-KEY> [--tests-dir tests]
Geprüft werden die IDs aus der ersten Spalte der Tabelle unter "Akzeptanzkriterien".
Exit 0 = alle AC-IDs abgedeckt, 1 = Lücken, 2 = Spec fehlt.
Die ID-Regel kommt aus storyflow.toml (ac_ids.pattern).

Gezählt werden nur Namen von Testfunktionen (Python: def test…, JS/TS: it/test("…")),
nicht Kommentare oder beliebiger Text. Die ID muss als Ganzes vorkommen: AC-S2-01 wird
nicht von test_ac_s2_014 abgedeckt. Übersprungene Tests (skip/xfail) zählen nicht.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import load_config, project_dir, spec_dir  # noqa: E402

SUFFIXES = {".py", ".ts", ".js", ".tsx", ".jsx", ".java", ".cs", ".go"}


def _section(text: str, heading: str) -> str:
    m = re.search(rf"^##+\s*{re.escape(heading)}.*?$(.*?)(?=^##\s|\Z)", text, re.MULTILINE | re.DOTALL)
    return m.group(1) if m else ""


def normalize(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "_", text).lower()


def test_names(text: str, suffix: str) -> tuple[list[str], int]:
    """Gibt (Namen aktiver Tests, Anzahl übersprungener Tests) zurück."""
    if suffix == ".py":
        names, skipped, decorators = [], 0, []
        for line in text.splitlines():
            s = line.strip()
            if s.startswith("@"):
                decorators.append(s)
                continue
            m = re.match(r"(?:async\s+)?def\s+(test\w*)", s)
            if m:
                if any(re.search(r"\b(skip|skipif|xfail)\b", d) for d in decorators):
                    skipped += 1
                else:
                    names.append(m.group(1))
            if s and not s.startswith("#"):
                decorators = []
        return names, skipped
    if suffix in {".ts", ".js", ".tsx", ".jsx"}:
        found = re.findall(r"\b(?:it|test)(\.\w+)?\(\s*(['\"`])(.+?)\2", text)
        names = [n for mod, _, n in found if mod not in (".skip", ".todo", ".fixme")]
        return names, len(found) - len(names)
    return re.findall(r"\b(\w*[Tt]est\w*)\s*\(", text), 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("--tests-dir", default="tests")
    args = ap.parse_args()

    cfg = load_config()
    spec = spec_dir(args.story) / "spec.md"
    if not spec.exists():
        print(f"Spec fehlt: {spec}")
        return 2

    rx = re.compile(cfg["ac_ids"]["pattern"])
    spec_text = spec.read_text(encoding="utf-8")
    # Nur die Akzeptanzkriterien zählen, und dort die ID in der ersten Tabellenspalte.
    # Erwähnungen im Fließtext (Nicht-Ziele, offene Fragen, Katalogverweise) verlangen keinen Test.
    scope = _section(spec_text, "Akzeptanzkriterien") or spec_text
    first_cell = re.compile(r"^\s*\|\s*(" + cfg["ac_ids"]["pattern"] + r")\s*\|", re.MULTILINE)
    ac_ids = sorted(set(first_cell.findall(scope))) or sorted(set(rx.findall(scope)))
    if not ac_ids:
        print("Keine AC-IDs in der Spec gefunden. Jede Akzeptanzanforderung braucht eine ID.")
        return 1

    tests_root = project_dir() / args.tests_dir
    names: list[str] = []
    skipped = 0
    if tests_root.exists():
        for f in tests_root.rglob("*"):
            if f.is_file() and f.suffix in SUFFIXES:
                found, skip = test_names(f.read_text(encoding="utf-8", errors="ignore"), f.suffix)
                names += [normalize(n) for n in found]
                skipped += skip

    def covered(ac_id: str) -> bool:
        pat = re.compile(rf"(?<![a-z0-9]){re.escape(normalize(ac_id))}(?![a-z0-9])")
        return any(pat.search(n) for n in names)

    missing = [a for a in ac_ids if not covered(a)]
    for a in ac_ids:
        print(f"{'OK  ' if a not in missing else 'FEHLT'} {a}")
    if skipped:
        print(f"Hinweis: {skipped} übersprungene Tests zählen nicht.")
    if missing:
        print(f"\n{len(missing)} von {len(ac_ids)} AC-IDs ohne aktiven Test.")
        return 1
    print(f"\nAlle {len(ac_ids)} AC-IDs haben Tests.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
