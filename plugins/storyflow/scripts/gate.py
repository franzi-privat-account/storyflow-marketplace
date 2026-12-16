#!/usr/bin/env python3
"""Quality Gate: führt alle deterministischen Prüfungen aus und schreibt den Nachweis.

Aufruf: gate.py <STORY-KEY> [--tests-dir tests]
Prüfungen: Tests, Lint, Feature-Test, Form der Spec, Freigaben und Analyse, AC-ID-Traceability, Secret-Scan.
Ergebnis: specs/<KEY>/evidence.json, Exit 0 nur wenn alles grün ist.
Dasselbe Skript läuft lokal (über /storyflow:verify) und in CI – so lässt
sich das Gate nicht durch das Modell "wegdiskutieren".
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _config import load_config, project_dir, spec_dir  # noqa: E402


def run(name: str, cmd: list[str] | str, shell: bool = False) -> dict:
    try:
        proc = subprocess.run(cmd, cwd=project_dir(), capture_output=True, text=True,
                              shell=shell, timeout=1800)
        out = (proc.stdout + proc.stderr)[-4000:]
        return {"check": name, "passed": proc.returncode == 0, "exit": proc.returncode, "tail": out}
    except subprocess.TimeoutExpired:
        return {"check": name, "passed": False, "exit": None, "tail": "Timeout"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("--tests-dir", default="tests")
    args = ap.parse_args()
    cfg = load_config()
    results = []

    test_cmd = cfg["tests"]["command"]
    if test_cmd:
        r = run("tests", test_cmd, shell=True)
        if not r["passed"] and "ModuleNotFoundError" in r["tail"]:
            r["hint"] = ("Tests scheitern an fehlenden Paketen. Läuft das Gate in der virtuellen "
                         "Umgebung des Projekts? Vorher aktivieren bzw. deren bin/ vorn in PATH setzen.")
        results.append(r)
    else:
        results.append({"check": "tests", "passed": False, "exit": None,
                        "tail": "Kein tests.command in storyflow.toml konfiguriert"})

    lint_cmd = cfg["tests"]["lint_command"]
    if lint_cmd:
        results.append(run("lint", lint_cmd, shell=True))

    # Standard-Feature-Test: fester End-to-End-/Integrationslauf des Projekts,
    # läuft bei jeder Story unabhängig davon, welche Tests der Builder geschrieben hat.
    feature_cmd = cfg["tests"]["feature_test_command"]
    if feature_cmd:
        results.append(run("feature-test", feature_cmd, shell=True))
    elif cfg["tests"]["feature_test_required"]:
        results.append({"check": "feature-test", "passed": False, "exit": None,
                        "tail": "feature_test_required = true, aber kein feature_test_command konfiguriert"})

    # Freigaben und Analyse: Build-Freigabe protokolliert, Spec 'reviewed' (Standard),
    # Pflichtanalyse abgeschlossen, keine offenen kritischen Befunde
    results.append(run("spec-format", [sys.executable, str(HERE / "spec_check.py"), args.story]))
    results.append(run("freigaben-analyse", [sys.executable, str(HERE / "state.py"), "can-build", args.story]))

    if cfg["tests"]["test_name_must_contain_ac_id"]:
        results.append(run("ac-id-traceability",
                           [sys.executable, str(HERE / "ac_id_check.py"), args.story, "--tests-dir", args.tests_dir]))

    results.append(run("secret-scan", [sys.executable, str(HERE / "secret_scan.py")]))

    passed = all(r["passed"] for r in results)
    evidence = {
        "story": args.story,
        "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "passed": passed,
        "results": results,
    }
    out = spec_dir(args.story)
    out.mkdir(parents=True, exist_ok=True)
    (out / "evidence.json").write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for r in results:
        print(f"{'PASS' if r['passed'] else 'FAIL'}  {r['check']}")
        if r.get("hint"):
            print(f"      Hinweis: {r['hint']}")
    print("\nGATE GRÜN" if passed else "\nGATE ROT – Details in evidence.json")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
