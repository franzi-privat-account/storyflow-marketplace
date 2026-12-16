#!/usr/bin/env python3
"""Quality Gate: führt alle deterministischen Prüfungen aus und schreibt den Nachweis.

Aufruf:
  gate.py <STORY-KEY> [--tests-dir tests]   Gate ausführen, specs/<KEY>/evidence.json schreiben
  gate.py fresh <STORY-KEY>                 Exit 0 = letztes Gate grün UND auf dem aktuellen Code-Stand

Jede Prüfung hat einen Status:
  PASS            bestanden
  FAIL            nicht bestanden – blockiert immer, auch bei optionalen Prüfungen
  NOT_CONFIGURED  kein Befehl hinterlegt – blockiert, wenn die Prüfung Pflicht ist ([gate] required)

Prüfungen: tests (komplette Unit-Suite), lint, feature-test, integration, spec-format,
freigaben-analyse, ac-id-traceability, secret-scan, reviews (Test- und Code-Review).
Die Testsuite blockiert zusätzlich, wenn keine Tests gelaufen sind oder mehr Tests übersprungen
wurden als [tests] allowed_skips erlaubt (xfail zählt nicht als übersprungen).

Ausgabe ist knapp: eine Zeile pro Prüfung. Details (Log-Ende) nur bei FAIL, in evidence.json.
Dasselbe Skript läuft lokal (/storyflow:verify) und in CI – so lässt sich das Gate nicht durch
das Modell "wegdiskutieren".
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _config import load_config, project_dir, spec_dir  # noqa: E402

PASS, FAIL, NOT_CONFIGURED = "PASS", "FAIL", "NOT_CONFIGURED"


def run(name: str, cmd: list[str] | str, shell: bool = False) -> dict:
    try:
        proc = subprocess.run(cmd, cwd=project_dir(), capture_output=True, text=True,
                              shell=shell, timeout=1800)
        out = proc.stdout + proc.stderr
        return {"check": name, "status": PASS if proc.returncode == 0 else FAIL,
                "exit": proc.returncode, "_out": out}
    except subprocess.TimeoutExpired:
        return {"check": name, "status": FAIL, "exit": None, "_out": "Timeout"}


def summary_line(out: str) -> str:
    lines = [l.strip() for l in out.strip().splitlines() if l.strip()]
    for l in reversed(lines):
        if re.search(r"\b(passed|failed|error|skipped|no tests ran|tests? ran|OK|FAILED)\b", l, re.IGNORECASE):
            return l.strip("= ")[:200]
    return lines[-1][:200] if lines else ""


def check_test_counts(r: dict, allowed_skips: int) -> None:
    """Keine Tests gelaufen oder unerlaubt übersprungen → FAIL (P0-05)."""
    out = r["_out"]
    if re.search(r"\bno tests ran\b|collected 0 items|\bRan 0 tests\b|\b0 passed\b(?!.*\bpassed)", out):
        r.update(status=FAIL, reason="Keine Tests gelaufen")
        return
    passed = sum(int(n) for n in re.findall(r"\b(\d+) passed\b", out))
    ran = re.search(r"\bRan (\d+) tests?\b", out)   # unittest
    if r["status"] == PASS and passed == 0 and not (ran and int(ran.group(1)) > 0) and re.search(r"\bpassed\b|\bRan \d", out) is None:
        r["note"] = "Anzahl der Tests nicht erkennbar (kein pytest/unittest-Format)"
    skipped = sum(int(n) for n in re.findall(r"\b(\d+) skipped\b", out))
    if skipped > allowed_skips:
        r.update(status=FAIL, reason=f"{skipped} Tests übersprungen, erlaubt sind {allowed_skips} ([tests] allowed_skips)")


def head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=project_dir(), capture_output=True,
                              text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def code_changed_since(commit: str) -> list[str]:
    from review import changed_since
    return changed_since(commit)


def fresh(story: str) -> int:
    ev = spec_dir(story) / "evidence.json"
    if not ev.exists():
        print("Kein Gate-Nachweis. Erst gate.py ausführen.")
        return 1
    data = json.loads(ev.read_text(encoding="utf-8"))
    if not data.get("passed"):
        print("Letztes Gate war rot.")
        return 1
    changed = code_changed_since(data.get("commit", ""))
    if not data.get("commit") or changed:
        print("Gate ist nicht aktuell: Code seit dem Gate-Lauf geändert (" + ", ".join(changed[:5]) + "). Gate erneut ausführen.")
        return 1
    print(f"Gate grün auf aktuellem Code-Stand ({data['commit'][:7]})")
    return 0


def main() -> int:
    if len(sys.argv) >= 3 and sys.argv[1] == "fresh":
        return fresh(sys.argv[2])
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("--tests-dir", default="tests")
    args = ap.parse_args()
    cfg = load_config()
    tests = cfg["tests"]
    gate = cfg["gate"]
    required = set(gate.get("required", []))
    if tests.get("feature_test_required"):
        required.add("feature-test")
    if tests.get("test_name_must_contain_ac_id") is False:
        required.discard("ac-id-traceability")
    results: list[dict] = []

    def command_check(name: str, cmd: str) -> dict:
        if not cmd:
            r = {"check": name, "status": NOT_CONFIGURED, "exit": None, "_out": ""}
        else:
            r = run(name, cmd, shell=True)
        results.append(r)
        return r

    r = command_check("tests", tests.get("command", ""))
    if r["status"] != NOT_CONFIGURED:
        check_test_counts(r, int(tests.get("allowed_skips", 0) or 0))
        if r["status"] == FAIL and "ModuleNotFoundError" in r["_out"]:
            r["hint"] = ("Tests scheitern an fehlenden Paketen. Läuft das Gate in der virtuellen "
                         "Umgebung des Projekts? Vorher aktivieren bzw. deren bin/ vorn in PATH setzen.")
    command_check("lint", tests.get("lint_command", ""))
    command_check("feature-test", tests.get("feature_test_command", ""))
    command_check("integration", tests.get("integration_command", ""))

    results.append(run("spec-format", [sys.executable, str(HERE / "spec_check.py"), args.story]))
    results.append(run("freigaben-analyse", [sys.executable, str(HERE / "state.py"), "can-build", args.story]))
    if "ac-id-traceability" in required or tests.get("test_name_must_contain_ac_id"):
        results.append(run("ac-id-traceability",
                           [sys.executable, str(HERE / "ac_id_check.py"), args.story, "--tests-dir", args.tests_dir]))
    results.append(run("secret-scan", [sys.executable, str(HERE / "secret_scan.py")]))
    results.append(run("reviews", [sys.executable, str(HERE / "review.py"), "check", args.story]))

    blocking = []
    for r in results:
        r["required"] = r["check"] in required
        if r["status"] == FAIL or (r["status"] == NOT_CONFIGURED and r["required"]):
            blocking.append(r["check"])
        r["passed"] = r["check"] not in blocking   # Kompatibilität (bis 0.2.9 nur passed)
        r["summary"] = r.get("reason") or (summary_line(r["_out"]) if r["status"] != NOT_CONFIGURED else "kein Befehl konfiguriert")
        if r["status"] == FAIL:
            r["tail"] = r["_out"][-4000:]
        r.pop("_out", None)

    passed = not blocking
    evidence = {
        "story": args.story,
        "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "commit": head(),
        "passed": passed,
        "blocking": blocking,
        "results": results,
    }
    out = spec_dir(args.story)
    out.mkdir(parents=True, exist_ok=True)
    (out / "evidence.json").write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for r in results:
        flag = "Pflicht" if r["required"] else "optional"
        print(f"{r['status']:<15}{r['check']:<20}({flag}) {r['summary']}")
        if r.get("hint"):
            print(f"{'':15}Hinweis: {r['hint']}")
    print("\nGATE GRÜN" if passed else "\nGATE ROT (" + ", ".join(blocking) + ") – Details in evidence.json")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
