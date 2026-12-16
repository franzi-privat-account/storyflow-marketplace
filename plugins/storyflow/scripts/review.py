#!/usr/bin/env python3
"""Review-Befunde pro Story in specs/<KEY>/reviews.json – macht die Review-Policy hart.

Aufruf:
  review.py add <KEY> <test|code> <kritisch|hoch|niedrig> "<Fundstelle>" "<Befund>" ["<Vorschlag>"]
                [--category security|compliance|datenschutz|refactoring|sonstiges]
  review.py complete <KEY> <test|code>           Review abgeschlossen (auch ohne Befunde), auf HEAD
  review.py resolve <KEY> <ID> --by "…" --reason "…"   Befund behoben (Fix + erneutes Review)
  review.py accept <KEY> <ID> --by "<Mensch>" --reason "…"
                                                 Hohen Befund bewusst akzeptieren (nur Mensch,
                                                 nie kritisch, nie Security/Compliance/Datenschutz)
  review.py check <KEY>                          Exit 0 = Reviews vollständig, aktuell, nichts offen
  review.py show <KEY>

Regeln (beide Modi, Express kompakt, Standard vertieft):
- Unabhängiges Test-Review UND Code-Review sind Pflicht. Fehlt eines, bleibt das Gate rot
  und der PR Draft.
- Kritische Befunde blockieren, bis sie behoben sind. Akzeptieren geht nicht.
- Hohe Befunde blockieren, bis sie behoben oder von einem Menschen mit Begründung akzeptiert
  sind. Security, Compliance und Datenschutz lassen sich nie akzeptieren.
- Ein Review gilt für den Code-Stand, auf dem es abgeschlossen wurde. Ändert sich danach
  Testcode, muss das Test-Review neu laufen; ändert sich anderer Code, das Code-Review
  (nur betroffene Reviews wiederholen, P1-06). specs/ zählt nicht.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import load_config, project_dir, spec_dir  # noqa: E402

KINDS = ("test", "code")
SEVERITIES = ("kritisch", "hoch", "niedrig")
CATEGORIES = ("security", "compliance", "datenschutz", "refactoring", "sonstiges")
NOT_ACCEPTABLE = {"security", "compliance", "datenschutz"}
TEST_FILE = re.compile(r"(^|/)(tests?|spec|__tests__)/|(^|/)test_[^/]*$|_test\.[a-z]+$|\.test\.[a-z]+$")


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _file(key: str) -> Path:
    return spec_dir(key) / "reviews.json"


def load(key: str) -> dict:
    p = _file(key)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save(key: str, data: dict) -> None:
    p = _file(key)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=project_dir(), capture_output=True, text=True,
                              timeout=20).stdout.strip()
    except Exception:
        return ""


def changed_since(commit: str) -> list[str]:
    """Geänderte Dateien seit `commit` bis Arbeitsstand (ohne specs/)."""
    if not commit:
        return []
    spec_prefix = load_config()["project"]["spec_dir"].rstrip("/") + "/"
    files = set(_git("diff", "--name-only", commit).splitlines())
    files |= set(_git("ls-files", "--others", "--exclude-standard").splitlines())
    return sorted(f for f in files if f and not f.startswith(spec_prefix))


def stale(kind: str, commit: str) -> list[str]:
    files = changed_since(commit)
    if kind == "test":
        return [f for f in files if TEST_FILE.search(f)]
    return [f for f in files if not TEST_FILE.search(f)]


def check(key: str) -> tuple[bool, list[str]]:
    data = load(key)
    problems: list[str] = []
    done = data.get("completed", {})
    for kind in KINDS:
        if kind not in done:
            problems.append(f"{'Test' if kind == 'test' else 'Code'}-Review fehlt (in beiden Modi Pflicht)")
            continue
        changed = stale(kind, done[kind].get("commit", ""))
        if changed:
            problems.append(f"{'Test' if kind == 'test' else 'Code'}-Review veraltet, danach geändert: "
                            + ", ".join(changed[:5]) + (" …" if len(changed) > 5 else ""))
    for f in data.get("findings", []):
        if f["status"] != "open":
            continue
        if f["severity"] == "kritisch":
            problems.append(f"Offener kritischer Befund {f['id']} ({f['where']})")
        elif f["severity"] == "hoch":
            problems.append(f"Offener hoher Befund {f['id']} ({f['where']}): beheben oder von einem Menschen akzeptieren lassen")
    return not problems, problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add"); a.add_argument("key"); a.add_argument("kind", choices=KINDS)
    a.add_argument("severity", choices=SEVERITIES); a.add_argument("where"); a.add_argument("text")
    a.add_argument("proposal", nargs="?", default=""); a.add_argument("--category", choices=CATEGORIES, default="sonstiges")
    c = sub.add_parser("complete"); c.add_argument("key"); c.add_argument("kind", choices=KINDS)
    for name in ("resolve", "accept"):
        r = sub.add_parser(name); r.add_argument("key"); r.add_argument("id")
        r.add_argument("--by", required=True); r.add_argument("--reason", required=True)
    for name in ("check", "show"):
        s = sub.add_parser(name); s.add_argument("key")
    args = ap.parse_args()
    data = load(args.key) or {"story": args.key, "findings": [], "completed": {}}

    if args.cmd == "add":
        fid = f"R{len(data['findings']) + 1}"
        data["findings"].append({"id": fid, "review": args.kind, "severity": args.severity,
                                 "category": args.category, "where": args.where, "text": args.text,
                                 "proposal": args.proposal, "status": "open", "created_at": now()})
        save(args.key, data)
        print(f"{fid} angelegt ({args.kind}, {args.severity}, {args.category})")
        return 0
    if args.cmd == "complete":
        data.setdefault("completed", {})[args.kind] = {"at": now(), "commit": _git("rev-parse", "HEAD")}
        save(args.key, data)
        print(f"{args.kind}-Review abgeschlossen auf {data['completed'][args.kind]['commit'][:7]}")
        return 0
    if args.cmd in ("resolve", "accept"):
        if not args.by.strip() or not args.reason.strip():
            print("--by und --reason dürfen nicht leer sein.", file=sys.stderr)
            return 2
        for f in data.get("findings", []):
            if f["id"] != args.id:
                continue
            if args.cmd == "accept":
                if f["severity"] == "kritisch":
                    print(f"{f['id']} ist kritisch und kann nicht akzeptiert werden, nur behoben.", file=sys.stderr)
                    return 2
                if f.get("category") in NOT_ACCEPTABLE:
                    print(f"{f['id']} betrifft {f['category']}: Pflichtprüfung, nicht akzeptierbar. Beheben.", file=sys.stderr)
                    return 2
                f.update(status="accepted", accepted_by=args.by, accepted_reason=args.reason, accepted_at=now())
            else:
                f.update(status="resolved", resolved_by=args.by, resolved_reason=args.reason, resolved_at=now())
            save(args.key, data)
            print(f"{args.id} {'akzeptiert' if args.cmd == 'accept' else 'behoben'} ({args.by})")
            return 0
        print(f"Befund {args.id} nicht gefunden", file=sys.stderr)
        return 2
    if args.cmd == "check":
        ok, problems = check(args.key)
        print("Reviews vollständig und aktuell" if ok else "Reviews nicht in Ordnung:\n- " + "\n- ".join(problems))
        return 0 if ok else 1
    print(json.dumps(data, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
