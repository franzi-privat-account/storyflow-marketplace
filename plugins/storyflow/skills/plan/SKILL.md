---
description: Erstellt aus der Spec einen kompakten Plan mit Tasks, Testplan und ggf. Refactoring. Im Standard-Modus mit unabhängigem Plan-Review.
argument-hint: <STORY-KEY>
disable-model-invocation: true
---

# /storyflow:plan – Architektur und Tasks

Story: `$ARGUMENTS`

Voraussetzung: `specs/<KEY>/spec.md` existiert, Form geprüft, keine offenen `[blocker]`.

1. Übergib dem Subagent `storyflow:planner` die Spec, die Constitution und die Patterns.
   Er schreibt einen **kompakten** `specs/<KEY>/plan.md` nach `${CLAUDE_PLUGIN_ROOT}/templates/plan.md`:
   betroffene Komponenten, Tasks (je unter 2 Stunden, mit AC-IDs, Abhängigkeiten, "Tests zuerst"),
   Testplan (pro AC-ID mindestens ein Testname mit der ID), Risiken. Keine Architekturprosa,
   zusätzliche Details nur, wenn die Story sie braucht.
2. **Refactoring** (P0-08): Nur, was für die Story nötig ist, und nur im Abschnitt
   "Refactoring" des Plans, je Punkt mit Grund und den betroffenen älteren AC-IDs und Tests.
   Ist der Umfang unklar, plane die volle Regression (alle Test-Suiten). Steht dort etwas
   anderes als "keins", braucht es bei der gemeinsamen Freigabe eine **eigene** Zustimmung;
   ohne sie blockiert ein Hook jeden Code-Commit.
3. **Nur Standard:** Übergib Spec und Plan an `storyflow:plan-reviewer`. Er sieht den
   Denkweg des Planers nicht. Arbeite seine Befunde ein oder begründe im Plan unter
   "Plan-Review", warum nicht. Danach protokollieren:
   ```bash
   bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/state.py" record <KEY> plan-review --result "<n> Befunde, eingearbeitet"
   ```
4. Prüfe selbst: Ist jede AC-ID durch mindestens einen Task und einen Test abgedeckt?
5. Kein eigenes Gate. Danach folgt `/storyflow:analyze` (beide Modi), dann die gemeinsame
   Freigabe (`/storyflow:next`, Phase 6).
