#!/usr/bin/env python3
"""Lauf-Zustand pro Story in specs/<KEY>/state.json, inklusive menschlicher Freigaben.

Aufruf:
  state.py init <KEY> <mode>                     Lauf anlegen (mode: express|standard)
  state.py phase <KEY> <phase>                   Phase setzen (siehe PHASES)
  state.py record <KEY> plan-review --result "…" Unabhängiges Plan-Review protokollieren (Standard)
  state.py approve <KEY> <plan|refactoring|acceptance> --by "<Name>"
                                                 Menschliche Freigabe protokollieren
  state.py can-approve <KEY>                     Exit 0 = alles für die gemeinsame Freigabe da
  state.py can-build <KEY>                       Exit 0 = Code-Commits erlaubt, 1 = blockiert
  state.py spec-locked <KEY>                     Exit 0 = Spec und Plan gesperrt (Freigabe gültig)
  state.py fix-attempt <KEY> --cause <ID>        Fix-Versuch für eine Ursache zählen; Exit 3 = Limit
  state.py fix-resolved <KEY> --cause <ID>       Ursache als behoben markieren
  state.py show <KEY>                            Zustand ausgeben

Ablauf ab 0.3.0 (beide Modi):
  Spec → Code-Analyse → Plan (Standard: + unabhängiges Plan-Review) → EINE gemeinsame
  Freigabe von Spec, Analyse und Plan durch einen Menschen → Build.

Gemeinsame Freigabe ("approve plan"):
  Nur möglich, wenn Spec-Form, Analyse (beide Modi Pflicht), Plan und im Standard-Modus das
  Plan-Review vorliegen, keine Größe L/XL und keine offenen Blocker-Fragen. Mit der Freigabe
  werden spec.md und plan.md gesperrt (Hooks guard_write.py / guard_bash.py).

Menschlicher Unlock:
  Ein Mensch trägt im Frontmatter der Spec `unlock: <Name> <Datum>` ein (oder ändert den Wert).
  Claude darf diese Zeile nicht schreiben (Hook). Ändert sich der Wert gegenüber dem Stand bei
  der Freigabe, ist die Freigabe ungültig: Spec und Plan sind wieder bearbeitbar, Code-Commits
  sind blockiert, bis erneut gemeinsam freigegeben wird.

Code-Commits (alles außerhalb von specs/) sind erst erlaubt, wenn
- die gemeinsame Freigabe gültig ist,
- das Analyse-Gate offen ist (analysis.py check),
- ein im Plan angekündigtes Refactoring gesondert freigegeben ist.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import load_config, spec_dir  # noqa: E402

PHASES = {"require", "analyze", "plan", "plan-review", "approval", "start", "build",
          "verify", "fix", "ship", "done", "blocked",
          # bis 0.2.9, für laufende Läufe weiter erlaubt
          "spec-review", "build-approval"}
APPROVALS = ("plan", "build", "refactoring", "acceptance")   # "build" = alter Name für "plan"


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _path(key: str) -> Path:
    return spec_dir(key) / "state.json"


def load(key: str) -> dict:
    p = _path(key)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"_broken": True}


def save(key: str, data: dict) -> None:
    p = _path(key)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# --- Spec lesen -------------------------------------------------------------------------------

def _spec_text(key: str) -> str:
    spec = spec_dir(key) / "spec.md"
    return spec.read_text(encoding="utf-8") if spec.exists() else ""


def frontmatter_value(text: str, field: str) -> str:
    m = re.match(r"^---\n(.*?)\n---", text.replace("\r\n", "\n"), re.DOTALL)
    if not m:
        return ""
    v = re.search(rf"^{re.escape(field)}:[ \t]*(.*)$", m.group(1), re.MULTILINE)
    return re.sub(r"\s+#.*$", "", v.group(1)).strip() if v else ""


def spec_status(key: str) -> str:
    return frontmatter_value(_spec_text(key), "status")


def spec_unlock(key: str) -> str:
    return frontmatter_value(_spec_text(key), "unlock")


def _section(text: str, heading: str) -> str:
    m = re.search(rf"^##+\s*{re.escape(heading)}.*?$(.*?)(?=^##\s|\Z)", text, re.MULTILINE | re.DOTALL)
    return m.group(1) if m else ""


def open_blockers(key: str) -> list[str]:
    """Offene Punkte mit [blocker] in der Spec (DoR: müssen vor der Freigabe geklärt sein)."""
    text = _spec_text(key)
    sec = _section(text, "Offene Punkte") + _section(text, "Offene Fragen an den Intent Owner")
    return [l.strip("- ").strip() for l in sec.splitlines()
            if re.search(r"\[blocker\]", l, re.IGNORECASE) and not re.search(r"~~|\[(erledigt|geklärt)\]", l, re.IGNORECASE)]


def plan_announces_refactoring(key: str) -> bool:
    plan = spec_dir(key) / "plan.md"
    if not plan.exists():
        return False
    sec = _section(plan.read_text(encoding="utf-8"), "Refactoring").strip()
    if not sec:
        return False
    first = sec.splitlines()[0].strip().lstrip("-* ").lower()
    return not first.startswith(("keins", "keines", "kein ", "kein.", "nein", "–", "-", "n/a"))


# --- Freigabe und Sperre -----------------------------------------------------------------------

def _plan_approval(data: dict) -> dict | None:
    appr = data.get("approvals", {})
    return appr.get("plan") or appr.get("build")


def approval_valid(key: str, data: dict | None = None) -> tuple[bool, str]:
    data = load(key) if data is None else data
    appr = _plan_approval(data)
    if not appr:
        return False, "Die gemeinsame Freigabe von Spec, Analyse und Plan fehlt."
    seen = appr.get("unlock_seen")
    if seen is None:   # Freigabe aus 0.2.x ohne Unlock-Bezug: gilt, solange niemand entsperrt
        seen = ""
    if spec_unlock(key) != seen:
        return False, ("Ein Mensch hat die Spec entsperrt (unlock). Die Freigabe ist damit ungültig: "
                       "Spec/Plan anpassen und erneut gemeinsam freigeben lassen.")
    return True, f"freigegeben von {appr.get('by')}"


def spec_locked(key: str) -> bool:
    data = load(key)
    return bool(data) and not data.get("_broken") and approval_valid(key, data)[0]


def approve_ready(key: str) -> tuple[bool, list[str]]:
    """Ist alles für die gemeinsame Freigabe da? Liefert die fehlenden Punkte."""
    from analysis import check as analysis_check, load as analysis_load
    from spec_check import check as form_check
    from risk import route_result

    data = load(key)
    missing: list[str] = []
    text = _spec_text(key)
    if not text:
        return False, ["spec.md fehlt"]
    errs = form_check(text, load_config()["ac_ids"]["pattern"])
    if errs:
        missing.append("Form der Spec: " + "; ".join(errs))
    mode, reasons = route_result(text, load_config()["risk"])
    if mode == "split":
        missing.append("Story zu groß (" + "; ".join(reasons) + "): erst schneiden")
    blockers = open_blockers(key)
    if blockers:
        missing.append("Offene Blocker-Fragen: " + " | ".join(blockers))
    if not analysis_load(key).get("completed_at"):
        missing.append("Code-Analyse nicht abgeschlossen (beide Modi Pflicht)")
    else:
        ok, msg = analysis_check(key)
        if not ok:
            missing.append(msg)
    if not (spec_dir(key) / "plan.md").exists():
        missing.append("plan.md fehlt")
    if data.get("mode") == "standard" and not data.get("reviews", {}).get("plan-review"):
        missing.append("Standard-Modus: unabhängiges Plan-Review fehlt (state.py record … plan-review)")
    return not missing, missing


def build_allowed(key: str) -> tuple[bool, str]:
    """Dürfen Code-Änderungen committet werden? Ohne Storyflow-Lauf gilt nur das Analyse-Gate."""
    from analysis import check as analysis_check

    data = load(key)
    if data.get("_broken"):
        return False, f"specs/{key}/state.json ist beschädigt. Ein Mensch muss den Zustand prüfen."
    if data:
        ok, msg = approval_valid(key, data)
        if not ok:
            return False, msg + " Erst Spec, Analyse und Plan zeigen und die Freigabe des Menschen einholen."
        if plan_announces_refactoring(key) and "refactoring" not in data.get("approvals", {}):
            return False, ("Der Plan kündigt Refactoring an. Das braucht eine eigene, ausdrückliche "
                           "Zustimmung des Menschen (state.py approve <KEY> refactoring).")
    return analysis_check(key)


# --- Fix-Grenzen ---------------------------------------------------------------------------------

def fix_attempt(key: str, data: dict, cause: str) -> tuple[int, str]:
    fx = load_config()["fix"]
    per_cause = int(fx.get("max_attempts_per_cause") or fx.get("max_attempts") or 3)
    max_causes = int(fx.get("max_causes") or 5)
    causes = data.setdefault("fix_causes", {})
    cause = cause.strip()
    if cause not in causes and len(causes) >= max_causes:
        data["phase"] = "blocked"
        data.setdefault("history", []).append({"at": now(), "phase": "blocked", "reason": f"Ursache {len(causes) + 1}: {cause}"})
        return 3, (f"Limit erreicht: schon {max_causes} verschiedene Ursachen in diesem Lauf. "
                   "Ein Mensch entscheidet: neu planen, schneiden oder abbrechen.")
    entry = causes.setdefault(cause, {"attempts": 0, "resolved": False})
    if entry["resolved"]:
        entry["resolved"] = False   # Ursache taucht wieder auf: zählt weiter
    entry["attempts"] += 1
    data["fix_attempts"] = sum(c["attempts"] for c in causes.values())
    data.setdefault("history", []).append({"at": now(), "phase": "fix", "cause": cause, "attempt": entry["attempts"]})
    if entry["attempts"] > per_cause:
        data["phase"] = "blocked"
        return 3, (f"Limit erreicht: {per_cause} erfolglose Versuche für Ursache '{cause}'. "
                   "Ein Mensch entscheidet: neu planen, schneiden oder abbrechen.")
    return 0, f"Fix-Versuch {entry['attempts']} von {per_cause} für Ursache '{cause}' ({len(causes)} von {max_causes} Ursachen)"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init"); i.add_argument("key"); i.add_argument("mode", choices=("express", "standard"))
    p = sub.add_parser("phase"); p.add_argument("key"); p.add_argument("phase")
    r = sub.add_parser("record"); r.add_argument("key"); r.add_argument("what", choices=("plan-review",))
    r.add_argument("--result", required=True)
    a = sub.add_parser("approve"); a.add_argument("key"); a.add_argument("what", choices=APPROVALS)
    a.add_argument("--by", required=True)
    for name in ("fix-attempt", "fix-resolved"):
        f = sub.add_parser(name); f.add_argument("key"); f.add_argument("--cause", required=True)
    for name in ("can-approve", "can-build", "spec-locked", "show"):
        s = sub.add_parser(name); s.add_argument("key")
    args = ap.parse_args(argv)
    key = args.key
    data = load(key)

    if args.cmd == "init":
        data = {"story": key, "mode": args.mode, "phase": "require", "fix_attempts": 0, "fix_causes": {},
                "approvals": {}, "reviews": {}, "started": now(), "history": [{"at": now(), "phase": "require"}]}
        save(key, data)
    elif args.cmd == "phase":
        if args.phase not in PHASES:
            print(f"Unbekannte Phase: {args.phase}. Erlaubt: {', '.join(sorted(PHASES))}", file=sys.stderr)
            return 2
        data["phase"] = args.phase
        data.setdefault("history", []).append({"at": now(), "phase": args.phase})
        save(key, data)
    elif args.cmd == "record":
        if not data:
            print(f"Kein Lauf für {key}. Erst state.py init.", file=sys.stderr)
            return 2
        data.setdefault("reviews", {})[args.what] = {"result": args.result, "at": now()}
        data.setdefault("history", []).append({"at": now(), "record": args.what})
        save(key, data)
    elif args.cmd == "approve":
        by = args.by.strip()
        if not by:
            print("--by braucht den Namen des Menschen, der freigibt.", file=sys.stderr)
            return 2
        if not data:
            print(f"Kein Lauf für {key}. Erst state.py init.", file=sys.stderr)
            return 2
        what = "plan" if args.what == "build" else args.what
        entry = {"by": by, "at": now()}
        if what == "plan":
            ok, missing = approve_ready(key)
            if not ok:
                print("Gemeinsame Freigabe noch nicht möglich:\n- " + "\n- ".join(missing), file=sys.stderr)
                return 2
            entry["unlock_seen"] = spec_unlock(key)
        data.setdefault("approvals", {})[what] = entry
        data.setdefault("history", []).append({"at": now(), "approval": what, "by": by})
        save(key, data)
        print(f"Freigabe '{what}' durch {by} protokolliert")
    elif args.cmd == "can-approve":
        ok, missing = approve_ready(key)
        print("Bereit für die gemeinsame Freigabe" if ok else "Fehlt noch:\n- " + "\n- ".join(missing))
        return 0 if ok else 1
    elif args.cmd == "can-build":
        ok, msg = build_allowed(key)
        print(msg if not ok else f"Build erlaubt ({msg})")
        return 0 if ok else 1
    elif args.cmd == "spec-locked":
        locked = spec_locked(key)
        print("gesperrt" if locked else "nicht gesperrt")
        return 0 if locked else 1
    elif args.cmd == "fix-attempt":
        code, msg = fix_attempt(key, data, args.cause)
        save(key, data)
        print(msg)
        if code:
            return code
    elif args.cmd == "fix-resolved":
        c = data.setdefault("fix_causes", {}).get(args.cause.strip())
        if not c:
            print(f"Ursache '{args.cause}' unbekannt.", file=sys.stderr)
            return 2
        c["resolved"] = True
        data.setdefault("history", []).append({"at": now(), "fix_resolved": args.cause})
        save(key, data)

    print(json.dumps(data, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except BrokenPipeError:  # Ausgabe abgeschnitten (z. B. "| head"): Zustand ist schon gespeichert
        sys.stderr.close()
        sys.exit(0)
