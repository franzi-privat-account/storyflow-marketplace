#!/usr/bin/env python3
"""Einfacher Secret-Scan (Basisschutz, kein Ersatz für ein Enterprise-Tool).

Aufruf:
  secret_scan.py [Pfad ...]   scannt Dateien; ohne Pfad: alle Dateien, die sich auf dem
                              Branch gegenüber dem Hauptbranch geändert haben (committet,
                              gestaged oder ungestaged)
Exit 0 = sauber, 1 = Fund.
In CI zusätzlich ein etabliertes Werkzeug (z. B. gitleaks) einsetzen.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import load_config, project_dir  # noqa: E402

PATTERNS = {
    "anthropic-key": r"sk-ant-[A-Za-z0-9_\-]{20,}",
    "openai-style-key": r"\bsk-[A-Za-z0-9]{32,}\b",
    "aws-access-key": r"\bAKIA[0-9A-Z]{16}\b",
    "github-token": r"\bgh[pousr]_[A-Za-z0-9]{30,}\b",
    "azure-conn-string": r"AccountKey=[A-Za-z0-9+/=]{40,}",
    "private-key": r"-----BEGIN (RSA |EC |OPENSSH |)PRIVATE KEY-----",
    "generic-assignment": r"(?i)\b(api[_-]?key|secret|password|passwd|token)\b\s*[:=]\s*['\"][^'\"\s]{12,}['\"]",
}


def find_secrets(text: str) -> list[str]:
    return [name for name, rx in PATTERNS.items() if re.search(rx, text or "")]


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=project_dir(), capture_output=True,
                              text=True, timeout=15).stdout
    except Exception:
        return ""


def _base_ref() -> str:
    names = list(load_config()["branching"]["protected"])
    for name in names:
        for ref in (f"origin/{name}", name):
            if _git("rev-parse", "--verify", "-q", ref).strip():
                return ref
    return ""


def changed_files() -> list[str]:
    """Alle Dateien, die gegenüber dem Hauptbranch neu oder geändert sind.

    Wichtig: auch bereits committete Änderungen. Der Builder committet pro Task, ein Scan
    nur über ungespeicherte Änderungen würde danach nichts mehr finden.
    """
    files: set[str] = set()
    base = _base_ref()
    if base:
        merge_base = _git("merge-base", "HEAD", base).strip()
        if merge_base:
            files |= set(_git("diff", "--name-only", "--diff-filter=ACM", merge_base, "HEAD").splitlines())
    files |= set(_git("diff", "--name-only", "--diff-filter=ACM", "HEAD").splitlines())
    files |= set(_git("diff", "--cached", "--name-only", "--diff-filter=ACM").splitlines())
    files |= set(_git("ls-files", "--others", "--exclude-standard").splitlines())
    return sorted(f for f in files if f)


def main(argv: list[str]) -> int:
    paths = argv or changed_files()
    findings = []
    for p in paths:
        path = Path(p) if Path(p).is_absolute() else project_dir() / p
        if not path.is_file() or path.stat().st_size > 2_000_000:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for name in find_secrets(text):
            findings.append(f"{p}: {name}")
    for f in findings:
        print(f"SECRET? {f}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
