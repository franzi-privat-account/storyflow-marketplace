#!/usr/bin/env python3
"""Lauf-Zustand pro Story in specs/<KEY>/state.json, inklusive menschlicher Freigaben.

Aufruf:
  state.py init <KEY> <mode>                     Lauf anlegen (mode: express|standard)
  state.py phase <KEY> <phase>                   Phase setzen (siehe PHASES)
  state.py approve <KEY> <build|acceptance> --by "<Name>"
                                                 Menschliche Freigabe protokollieren
  state.py can-build <KEY>                       Exit 0 = Code-Commits erlaubt, 1 = blockiert
  state.py fix-attempt <KEY>                     Fix-Versuch zählen; Exit 3, wenn das Limit erreicht ist
  state.py show <KEY>                            Zustand ausgeben

Der Zustand macht Läufe übergabefähig: Ein anderes Teammitglied kann mit
/storyflow:next <KEY> dort weitermachen, wo der Lauf steht.

Code-Commits (alles außerhalb von specs/) sind erst erlaubt, wenn
- der Build freigegeben ist (approve build, nach dem Plan, in beiden Modi),
- im Standard-Modus die Spec den Status 'reviewed' hat (setzt nur der Intent Owner),
- das Analyse-Gate offen ist (analysis.py check).
Der Hook guard_bash.py und gate.py prüfen das über can-build.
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

PHASES = {"require", "spec-review", "plan", "analyze", "build-approval", "start", "build",
          "verify", "fix", "ship", "done", "blocked"}
APPROVALS = ("build", "acceptance")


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


def spec_status(key: str) -> str:
    """Status aus dem Frontmatter der Spec ('' wenn keine Spec)."""
    spec = spec_dir(key) / "spec.md"
    if not spec.exists():
        return ""
    m = re.search(r"^status:\s*([\w-]+)", spec.read_text(encoding="utf-8"), re.MULTILINE)
    return m.group(1) if m else ""


def build_allowed(key: str) -> tuple[bool, str]:
    """Dürfen Code-Änderungen committet werden? Ohne Storyflow-Lauf gilt nur das Analyse-Gate."""
    from analysis import check as analysis_check

    data = load(key)
    if data.get("_broken"):
        return False, f"specs/{key}/state.json ist beschädigt. Ein Mensch muss den Zustand prüfen."
    if data:
        if "build" not in data.get("approvals", {}):
            return False, ("Build ist noch nicht freigegeben. Erst Plan (und im Standard-Modus die "
                           "Analyse) zeigen und die Freigabe des Menschen einholen.")
        if data.get("mode") == "standard" and spec_status(key) != "reviewed":
            return False, ("Standard-Modus: Die Spec braucht den Status 'reviewed'. Den setzt nur "
                           "der Intent Owner (Spec-Runde).")
    return analysis_check(key)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init"); i.add_argument("key"); i.add_argument("mode", choices=("express", "standard"))
    p = sub.add_parser("phase"); p.add_argument("key"); p.add_argument("phase")
    a = sub.add_parser("approve"); a.add_argument("key"); a.add_argument("what", choices=APPROVALS)
    a.add_argument("--by", required=True)
    for name in ("can-build", "fix-attempt", "show"):
        s = sub.add_parser(name); s.add_argument("key")
    args = ap.parse_args(argv)
    key = args.key
    data = load(key)

    if args.cmd == "init":
        data = {"story": key, "mode": args.mode, "phase": "require", "fix_attempts": 0,
                "approvals": {}, "started": now(), "history": [{"at": now(), "phase": "require"}]}
        save(key, data)
    elif args.cmd == "phase":
        if args.phase not in PHASES:
            print(f"Unbekannte Phase: {args.phase}. Erlaubt: {', '.join(sorted(PHASES))}", file=sys.stderr)
            return 2
        data["phase"] = args.phase
        data.setdefault("history", []).append({"at": now(), "phase": args.phase})
        save(key, data)
    elif args.cmd == "approve":
        by = args.by.strip()
        if not by:
            print("--by braucht den Namen des Menschen, der freigibt.", file=sys.stderr)
            return 2
        if not data:
            print(f"Kein Lauf für {key}. Erst state.py init.", file=sys.stderr)
            return 2
        data.setdefault("approvals", {})[args.what] = {"by": by, "at": now()}
        data.setdefault("history", []).append({"at": now(), "approval": args.what, "by": by})
        save(key, data)
        print(f"Freigabe '{args.what}' durch {by} protokolliert")
    elif args.cmd == "can-build":
        ok, msg = build_allowed(key)
        print(msg if not ok else f"Build erlaubt ({msg})")
        return 0 if ok else 1
    elif args.cmd == "fix-attempt":
        limit = int(load_config()["fix"]["max_attempts"])
        data["fix_attempts"] = int(data.get("fix_attempts", 0)) + 1
        data.setdefault("history", []).append({"at": now(), "phase": "fix", "attempt": data["fix_attempts"]})
        if data["fix_attempts"] > limit:
            data["phase"] = "blocked"
            save(key, data)
            print(f"Fix-Limit ({limit}) erreicht. Ein Mensch entscheidet: neu planen, schneiden oder abbrechen.")
            return 3
        save(key, data)
        print(f"Fix-Versuch {data['fix_attempts']} von {limit}")

    print(json.dumps(data, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except BrokenPipeError:  # Ausgabe abgeschnitten (z. B. "| head"): Zustand ist schon gespeichert
        sys.stderr.close()
        sys.exit(0)
