#!/usr/bin/env python3
"""Analyse-Befunde pro Story in specs/<KEY>/analysis.json – macht das Analyse-Gate hart.

Aufruf:
  analysis.py add <KEY> <kritisch|hoch|niedrig> "<Fundstelle>" "<Befund>" ["<Vorschlag>"]
  analysis.py complete <KEY>                     Analyse abgeschlossen (auch ohne Befunde)
  analysis.py resolve <KEY> <ID> --reason "…" --by "…"
  analysis.py check <KEY>                        Exit 0 = Bauen erlaubt, 1 = blockiert
  analysis.py required <KEY>                     Exit 0 = Analyse Pflicht, 1 = nicht Pflicht
  analysis.py show <KEY>

Pflicht ist die Analyse im Standard-Modus (Express überspringt sie).
Mit `[analysis] required_in_express = true` ist sie zusätzlich im Express-Modus Pflicht,
sobald die Spec unter "Betroffene Dateien" eine Datei nennt, die es im Repo schon gibt
(Bestandscode). Das entscheidet dieses Skript, nicht das Modell.

Ein kritischer Befund blockiert Commits außerhalb von specs/ (Hook guard_bash.py)
und macht das Gate rot, bis er mit Begründung aufgelöst ist. Jede Auflösung wird mit
Person, Zeit und Grund protokolliert und erscheint im PR.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import load_config, project_dir, spec_dir  # noqa: E402

SEVERITIES = ("kritisch", "hoch", "niedrig")


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _file(key: str) -> Path:
    return spec_dir(key) / "analysis.json"


def load(key: str) -> dict:
    p = _file(key)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save(key: str, data: dict) -> None:
    p = _file(key)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _section(text: str, heading: str) -> str:
    m = re.search(rf"^##+\s*{re.escape(heading)}.*?$(.*?)(?=^##\s|\Z)", text, re.MULTILINE | re.DOTALL)
    return m.group(1) if m else ""


def required(key: str) -> tuple[bool, str]:
    state_file = spec_dir(key) / "state.json"
    if state_file.exists():
        try:
            if json.loads(state_file.read_text(encoding="utf-8")).get("mode") == "standard":
                return True, "Standard-Modus"
        except json.JSONDecodeError:
            pass
    if not load_config()["analysis"]["required_in_express"]:
        return False, "Express (Analyse wird übersprungen)"
    spec = spec_dir(key) / "spec.md"
    if spec.exists():
        touched = re.findall(r"^\s*-\s*`?([\w./\-]+)`?(?:[ \t].*)?$",
                             _section(spec.read_text(encoding="utf-8"), "Betroffene Dateien"), re.MULTILINE)
        existing = [t for t in touched if (project_dir() / t).is_file()]
        if existing:
            return True, f"Bestandscode betroffen: {', '.join(existing[:3])}"
    return False, "Express ohne Bestandscode"


def check(key: str) -> tuple[bool, str]:
    data = load(key)
    need, why = required(key)
    if need and not data.get("completed_at"):
        return False, f"Analyse ist Pflicht ({why}), aber noch nicht abgeschlossen. Erst /storyflow:analyze."
    open_crit = [f for f in data.get("findings", []) if f["severity"] == "kritisch" and f["status"] == "open"]
    if open_crit:
        ids = ", ".join(f"{f['id']} ({f['where']})" for f in open_crit)
        return False, f"Offene kritische Analyse-Befunde: {ids}. Erst Plan anpassen oder Intent Owner entscheiden lassen."
    return True, "Analyse-Gate offen" + ("" if need else f" ({why})")


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add"); a.add_argument("key"); a.add_argument("severity", choices=SEVERITIES)
    a.add_argument("where"); a.add_argument("text"); a.add_argument("proposal", nargs="?", default="")
    c = sub.add_parser("complete"); c.add_argument("key")
    r = sub.add_parser("resolve"); r.add_argument("key"); r.add_argument("id")
    r.add_argument("--reason", required=True); r.add_argument("--by", required=True)
    for name in ("check", "required", "show"):
        s = sub.add_parser(name); s.add_argument("key")
    args = ap.parse_args()

    if args.cmd == "add":
        data = load(args.key) or {"story": args.key, "findings": []}
        fid = f"A{len(data['findings']) + 1}"
        data["findings"].append({"id": fid, "severity": args.severity, "where": args.where,
                                 "text": args.text, "proposal": args.proposal,
                                 "status": "open", "created_at": now()})
        save(args.key, data)
        print(f"{fid} angelegt ({args.severity})")
        return 0
    if args.cmd == "complete":
        data = load(args.key) or {"story": args.key, "findings": []}
        data["completed_at"] = now()
        save(args.key, data)
        print("Analyse abgeschlossen")
        return 0
    if args.cmd == "resolve":
        data = load(args.key)
        for f in data.get("findings", []):
            if f["id"] == args.id:
                f.update(status="resolved", resolved_by=args.by, resolved_reason=args.reason, resolved_at=now())
                save(args.key, data)
                print(f"{args.id} aufgelöst durch {args.by}")
                return 0
        print(f"Befund {args.id} nicht gefunden", file=sys.stderr)
        return 2
    if args.cmd == "required":
        need, why = required(args.key)
        print(("Pflicht: " if need else "Nicht Pflicht: ") + why)
        return 0 if need else 1
    if args.cmd == "check":
        ok, msg = check(args.key)
        print(msg)
        return 0 if ok else 1
    print(json.dumps(load(args.key), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
