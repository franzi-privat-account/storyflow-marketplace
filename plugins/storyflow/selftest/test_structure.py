"""Strukturtest des Plugins: Frontmatter, Verweise zwischen Skills, Skripten und Vorlagen.

Prüft nicht, was das Modell tut, aber dass der Orchestrator die Phasen überhaupt erreichen
kann. v0.2.4 rief Phasen-Skills über das Skill-Tool auf, obwohl `disable-model-invocation`
genau das verhindert. Solche Fehler fängt dieser Test.
"""
import json
import re
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent
SKILLS = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
AGENTS = sorted((PLUGIN / "agents").glob("*.md"))

# Felder laut Claude-Code-Doku (Subagents); hooks, mcpServers und permissionMode
# werden bei Plugin-Subagents ignoriert und sind deshalb hier nicht erlaubt.
AGENT_FIELDS = {"name", "description", "tools", "disallowedTools", "model", "maxTurns", "skills",
                "memory", "background", "effort", "isolation", "color", "initialPrompt"}
SKILL_FIELDS = {"name", "description", "argument-hint", "disable-model-invocation", "user-invocable",
                "allowed-tools", "model", "arguments"}


def frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    assert m, f"{path}: Frontmatter fehlt"
    try:
        import yaml  # type: ignore
        return yaml.safe_load(m.group(1))
    except ImportError:
        return {k.strip(): v.strip() for k, v in (l.split(":", 1) for l in m.group(1).splitlines() if ":" in l)}


@pytest.mark.parametrize("path", SKILLS, ids=lambda p: p.parent.name)
def test_skill_frontmatter(path):
    fm = frontmatter(path)
    assert fm.get("description"), f"{path}: description fehlt"
    assert set(fm) <= SKILL_FIELDS, f"{path}: unbekannte Felder {set(fm) - SKILL_FIELDS}"


@pytest.mark.parametrize("path", AGENTS, ids=lambda p: p.stem)
def test_agent_frontmatter(path):
    fm = frontmatter(path)
    assert fm.get("name") == path.stem and fm.get("description")
    assert set(fm) <= AGENT_FIELDS, f"{path}: unbekannte oder bei Plugins ignorierte Felder {set(fm) - AGENT_FIELDS}"


def test_orchestrator_reads_phase_files_instead_of_invoking_skills():
    nxt = (PLUGIN / "skills" / "next" / "SKILL.md").read_text(encoding="utf-8")
    assert "${CLAUDE_PLUGIN_ROOT}/skills/<phase>/SKILL.md" in nxt
    phases = set(re.findall(r"^\|\s*\d+\s*\|[^|]*\|\s*`([a-z-]+)`", nxt, re.MULTILINE))
    phases -= {"risk.py"}
    assert {"require", "plan", "analyze", "start", "build", "verify", "fix", "ship"} <= phases
    for ph in phases:
        assert (PLUGIN / "skills" / ph / "SKILL.md").is_file(), f"Phase {ph} ohne SKILL.md"
    # Ein Phasen-Skill, den Claude nicht aufrufen darf, darf nicht per Skill-Tool angesteuert werden
    assert not re.search(r"Skill-Tool\s+(auf|aufrufen)", nxt)


def test_referenced_scripts_and_templates_exist():
    for path in SKILLS:
        text = path.read_text(encoding="utf-8")
        for kind, name in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/(scripts|templates)/([\w.-]+)", text):
            assert (PLUGIN / kind / name).is_file(), f"{path}: {kind}/{name} fehlt"


def test_phases_used_in_skills_are_known_to_state():
    sys.path.insert(0, str(PLUGIN / "scripts"))
    from state import PHASES
    for path in SKILLS:
        for ph in re.findall(r"state\.py\" phase <KEY> ([a-z-]+)", path.read_text(encoding="utf-8")):
            assert ph in PHASES, f"{path}: Phase '{ph}' kennt state.py nicht"


def test_reviewers_cannot_edit():
    for name in ("analyst", "code-reviewer", "test-reviewer", "plan-reviewer"):
        tools = str(frontmatter(PLUGIN / "agents" / f"{name}.md").get("tools", ""))
        assert "Write" not in tools and "Edit" not in tools, name


def test_plugin_version_matches_marketplace_tag():
    version = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    root = PLUGIN.parents[2]
    workflow = root / "goae-project-pack" / ".github" / "workflows" / "storyflow-gates.yml"
    if workflow.exists():
        assert f"ref: v{version}" in workflow.read_text(encoding="utf-8")
