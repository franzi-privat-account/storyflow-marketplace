"""Gemeinsame Hilfsfunktionen: Projekt-Konfiguration (storyflow.toml) laden.

Die Konfiguration liegt im Projekt-Repo, nicht im Plugin. Dadurch bleibt
das Plugin generisch und jedes Projekt bringt seine eigenen Regeln mit.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None

DEFAULTS = {
    "project": {"key": "PROJ", "spec_dir": "specs"},
    "branching": {"protected": ["main", "master"], "pattern": "feature/{key}-{slug}"},
    "tests": {"command": "", "lint_command": "", "feature_test_command": "",
              "integration_command": "", "feature_test_required": False,
              "test_name_must_contain_ac_id": True, "allowed_skips": 0},
    # Gate: welche Prüfungen Pflicht sind. Pflicht + nicht konfiguriert = NOT_CONFIGURED und rot.
    # Optional + nicht konfiguriert = NOT_CONFIGURED, blockiert nicht. FAIL blockiert immer.
    "gate": {"required": ["tests", "spec-format", "freigaben-analyse", "ac-id-traceability",
                          "secret-scan", "reviews"],
             "optional": ["lint", "feature-test", "integration"]},
    "ac_ids": {"pattern": r"AC-(?:[A-Z0-9]+-)*[0-9]+"},
    "risk": {"standard_paths": [], "standard_keywords": [], "always_standard_labels": [],
             "standard_checks": ["Authentifizierung oder Rechte", "Secrets oder Konfiguration",
                                 "Infrastruktur oder Deployment"],
             "split_sizes": ["L", "XL"],
             # Risikomerkmale, die Claude in der Spec ankreuzt ("## Risikomerkmale") und die Standard auslösen
             "standard_features": ["Authentifizierung oder Rechte", "Secrets oder Konfiguration",
                                   "Infrastruktur oder Deployment", "Datenmigration oder Schemaänderung",
                                   "Neue externe Schnittstelle"]},
    "analysis": {"required_in_express": True},   # ab 0.3.0 in beiden Modi Pflicht (Schalter ohne Wirkung)
    "fix": {"max_attempts": 3, "max_attempts_per_cause": 3, "max_causes": 5},
    "guard": {"protected_paths": [], "blocked_commands": []},
    "jira": {"write_enabled": False, "status_in_progress": "In Progress", "status_in_review": "", "status_done": "Done"},
    "sources": {"jira_project": "", "confluence_space": "", "decision_hub_page": "",
                "decision_hub_page_id": "", "test_catalog": ""},
    "github": {"create_issue": False, "draft_pr_on_start": True},
}


def find_root(start: Path) -> Path | None:
    """Nächster Ordner ab `start` aufwärts, der eine storyflow.toml enthält."""
    start = start.resolve()
    for d in (start, *start.parents):
        if (d / "storyflow.toml").is_file():
            return d
    return None


def use_project_of(start: Path) -> None:
    """Für Hooks: Projekt an Arbeitsordner oder Zieldatei festmachen, nicht am Startordner
    der Sitzung. Sonst prüfen die Guards den falschen Ordner, wenn Claude Code in einem
    übergeordneten Ordner gestartet wurde oder mehrere Repos offen sind."""
    root = find_root(start)
    if root:
        os.environ["STORYFLOW_PROJECT_DIR"] = str(root)


def project_dir() -> Path:
    """Projektordner: gesetzt von use_project_of, sonst storyflow.toml ab dem aktuellen
    Ordner aufwärts, sonst CLAUDE_PROJECT_DIR (und darüber), sonst der aktuelle Ordner."""
    explicit = os.environ.get("STORYFLOW_PROJECT_DIR")
    if explicit:
        return Path(explicit).resolve()
    cwd = Path(os.getcwd()).resolve()
    root = find_root(cwd)
    if root:
        return root
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return find_root(Path(env)) or Path(env).resolve()
    return cwd


def _merge(base: dict, extra: dict) -> dict:
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in base.items()}
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config() -> dict:
    path = project_dir() / "storyflow.toml"
    if not path.exists():
        return DEFAULTS
    if tomllib is None:
        # Nicht still auf Standardwerte zurückfallen: sonst wären geschützte Pfade und Regeln aus.
        print("storyflow: Python 3.11+ (tomllib) nötig, um storyflow.toml zu lesen.", file=sys.stderr)
        sys.exit(2)
    with path.open("rb") as fh:
        try:
            data = tomllib.load(fh)
        except Exception as exc:  # fehlerhafte Konfiguration darf Regeln nicht abschalten
            print(f"storyflow: storyflow.toml ist fehlerhaft: {exc}", file=sys.stderr)
            sys.exit(2)
    return _merge(DEFAULTS, data)


def spec_dir(story_key: str) -> Path:
    cfg = load_config()
    return project_dir() / cfg["project"]["spec_dir"] / story_key
